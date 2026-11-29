import asyncio
import json
import os
import random
import websockets

PLAYERS = {}
phase = "LOBBY"  # "LOBBY", "RACING", "INTERMISSION"
lobby_countdown = 15
round_num = 1
MAX_ROUNDS = 5
level_seed = random.randint(1, 999999)
winner_info = None
finish_order = []

async def game_manager():
    global phase, lobby_countdown, round_num, level_seed, winner_info, finish_order
    while True:
        if len(PLAYERS) == 0:
            # Reset immediately if everyone disconnects
            phase = "LOBBY"
            lobby_countdown = 15
            round_num = 1
            winner_info = None
            finish_order = []
            await asyncio.sleep(0.5)
            continue

        if phase == "LOBBY":
            await asyncio.sleep(1)
            lobby_countdown -= 1
            if lobby_countdown <= 0:
                for p in PLAYERS.values():
                    p["active"] = True
                    p["score"] = 0
                round_num = 1
                finish_order = []
                winner_info = None
                level_seed = random.randint(1, 999999)
                phase = "RACING"
        else:
            await asyncio.sleep(0.2)

        else:
            await asyncio.sleep(0.2)

async def end_round_sequence():
    global phase, round_num, level_seed, winner_info, finish_order, lobby_countdown
    await asyncio.sleep(5)
    winner_info = None
    finish_order = []
    if round_num < MAX_ROUNDS:
        round_num += 1
        level_seed = random.randint(1, 999999)
    else:
        # 5 rounds complete! Show final podium for 8s, then reopen lobby for new players
        phase = "INTERMISSION"
        await asyncio.sleep(8)
        for p in PLAYERS.values():
            p["active"] = True
            p["score"] = 0
        lobby_countdown = 15
        phase = "LOBBY"

async def handle_player(websocket):
    global winner_info
    player_id = str(id(websocket))
    # New players can join immediately if in LOBBY; otherwise they spectate until round 5 ends
    can_play_now = (phase == "LOBBY")
    PLAYERS[websocket] = {
        "id": player_id,
        "name": "Player",
        "x": 120.0,
        "y": 1220.0,
        "color": [random.randint(80, 255) for _ in range(3)],
        "score": 0,
        "active": can_play_now,
    }

    try:
        async for message in websocket:
            data = json.loads(message)
            if "name" in data:
                PLAYERS[websocket]["name"] = str(data["name"])[:15]
            if "x" in data and "y" in data:
                PLAYERS[websocket]["x"] = data["x"]
                PLAYERS[websocket]["y"] = data["y"]

            if phase == "RACING" and PLAYERS[websocket]["active"] and data.get("won"):
                if player_id not in finish_order:
                    finish_order.append(player_id)
                    place = len(finish_order)
                    pts = {1: 3, 2: 2, 3: 1}.get(place, 0)
                    PLAYERS[websocket]["score"] += pts
                    if place == 1:
                        win_time = data.get("time", 0.0)
                        winner_info = f"{PLAYERS[websocket]['name']} ({win_time:.2f}s)"
                        asyncio.create_task(end_round_sequence())

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        if websocket in PLAYERS:
            del PLAYERS[websocket]

async def broadcast_state():
    while True:
        if PLAYERS:
            payload = json.dumps({
                "players": list(PLAYERS.values()),
                "phase": phase,
                "countdown": lobby_countdown,
                "round": round_num,
                "max_rounds": MAX_ROUNDS,
                "seed": level_seed,
                "winner": winner_info,
            })
            await asyncio.gather(
                *[ws.send(payload) for ws in list(PLAYERS.keys())],
                return_exceptions=True,
            )
        await asyncio.sleep(1 / 30)

async def main():
    port = int(os.environ.get("PORT", 8765))
    asyncio.create_task(game_manager())
    asyncio.create_task(broadcast_state())
    async with websockets.serve(handle_player, "0.0.0.0", port):
        print(f"5-Round Match Server running on port {port}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
