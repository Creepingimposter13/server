import asyncio
import json
import os
import random
import websockets

PLAYERS = {}
winner_name = None
round_id = 1

async def reset_round_after_delay():
    global winner_name, round_id
    await asyncio.sleep(5)  # Show winner banner for 5 seconds
    winner_name = None
    round_id += 1  # Tells all clients to teleport back to the start

async def handle_player(websocket):
    global winner_name
    player_id = str(id(websocket))
    PLAYERS[websocket] = {
        "id": player_id,
        "name": "Player",
        "x": 100.0,
        "y": 400.0,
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

            # First player to send "won": True triggers the win & 5-second reset
            if data.get("won") and winner_name is None:
                winner_name = PLAYERS[websocket]["name"]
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
                "winner": winner_name,
                "round": round_id,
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
        print(f"Parkour Server running on port {port}")
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
