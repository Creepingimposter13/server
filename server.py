import asyncio
import json
import os
import random
import websockets

PLAYERS = {}
winner_info = None
round_id = 1
level_seed = random.randint(1, 999999)

async def reset_round_after_delay():
    global winner_info, round_id, level_seed
    await asyncio.sleep(5)
    winner_info = None
    round_id += 1
    level_seed = random.randint(1, 999999)  # Fresh random course every round!

async def handle_player(websocket):
    global winner_info
    player_id = str(id(websocket))
    PLAYERS[websocket] = {
        "id": player_id,
        "name": "Player",
        "x": 120.0,
        "y": 1020.0,
        "color": [random.randint(80, 255) for _ in range(3)],
    }

    try:
        async for message in websocket:
            data = json.loads(message)
            if "name" in data:
                PLAYERS[websocket]["name"] = str(data["name"])[:15]
            if "x" in data and "y" in data:
                PLAYERS[websocket]["x"] = data["x"]
                PLAYERS[websocket]["y"] = data["y"]

            if data.get("won") and winner_info is None:
                win_time = data.get("time", 0.0)
                winner_info = f"{PLAYERS[websocket]['name']} ({win_time:.2f}s)"
                asyncio.create_task(reset_round_after_delay())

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
                "winner": winner_info,
                "round": round_id,
                "seed": level_seed,
            })
            await asyncio.gather(
                *[ws.send(payload) for ws in list(PLAYERS.keys())],
                return_exceptions=True,
            )
        await asyncio.sleep(1 / 30)

async def main():
    port = int(os.environ.get("PORT", 8765))
    asyncio.create_task(broadcast_state())
    async with websockets.serve(handle_player, "0.0.0.0", port):
        print(f"Random Parkour Server running on port {port}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
