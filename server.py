import asyncio
import json
import os
import random
import time
import websockets

PLAYERS = {}
phase = "LOBBY"  # "LOBBY", "RACING", "INTERMISSION"
lobby_countdown = 15
round_num = 1
MAX_ROUNDS = 5
level_seed = random.randint(1, 999999)
winner_info = None
finish_order = []
match_id = 0

def reset_server_to_lobby():
    global phase, lobby_countdown, round_num, winner_info, finish_order, match_id
    match_id += 1
    phase = "LOBBY"
    lobby_countdown = 15
    round_num = 1
    winner_info = None
    finish_order = []
    for p in PLAYERS.values():
        p["active"] = True
        p["score"] = 0

def purge_stale_players():
    now = time.time()
    stale_ws = [ws for ws, p in list(PLAYERS.items()) if now - p.get("last_seen", now) > 1.2]
    for ws in stale_ws:
        PLAYERS.pop(ws, None)

def check_empty_or_no_racers():
    purge_stale_players()
    if len(PLAYERS) == 0:
        if phase != "LOBBY" or lobby_countdown != 15 or round_num != 1:
            reset_server_to_lobby()
        return True
    if phase in ("RACING", "INTERMISSION"):
        active_count = sum(1 for p in PLAYERS.values() if p.get("active"))
        if active_count == 0:
            reset_server_to_lobby()
            return True
    return False

async def game_manager():
    global phase, lobby_countdown, round_num, level_seed, winner_info, finish_order
    while True:
        if check_empty_or_no_racers():
            await asyncio.sleep(0.3)
            continue

        if phase == "LOBBY":
            await asyncio.sleep(1)
            if check_empty_or_no_racers():
                continue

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

async def end_round_sequence(expected_match_id):
    global phase, round_num, level_seed, winner_info, finish_order, lobby_countdown
    await asyncio.sleep(5)
    if match_id != expected_match_id or check_empty_or_no_racers():
        return

    winner_info = None
    finish_order = []
    if round_num < MAX_ROUNDS:
        round_num += 1
        level_seed = random.randint(1, 999999)
    else:
        phase = "INTERMISSION"
        await asyncio.sleep(8)
        if match_id != expected_match_id or check_empty_or_no_racers():
            return
        reset_server_to_lobby()

async def handle_player(websocket):
    global winner_info
    check_empty_or_no_racers()

    player_id = str(id(websocket))
    can_play_now = (phase == "LOBBY")
    PLAYERS[websocket] = {
        "id": player_id,
        "name": "Player",
        "x": 120.0,
        "y": 1220.0,
        "color": [random.randint(80, 255) for _ in range(3)],
        "score": 0,
        "active": can_play_now,
        "last_seen": time.time(),
    }

    try:
        async for message in websocket:
            if websocket not in PLAYERS:
                break
            PLAYERS[websocket]["last_seen"] = time.time()
            data = json.loads(message)
            if "client_id" in data:
                PLAYERS[websocket]["client_id"] = str(data["client_id"])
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
                        asyncio.create_task(end_round_sequence(match_id))

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        PLAYERS.pop(websocket, None)
        check_empty_or_no_racers()

async def broadcast_state():
    while True:
        if PLAYERS:
            payload = json.dumps({
                "players": [
                    {k: v for k, v in p.items() if k != "last_seen"}
                    for p in list(PLAYERS.values())
                ],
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
