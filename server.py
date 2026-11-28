import asyncio
import json
import os
import random
import websockets

# Stores connected players: {websocket: {"id": str, "x": float, "y": float, "color": list}}
PLAYERS = {}

async def handle_player(websocket):
    player_id = str(id(websocket))
    # Spawn at a random spot with a bright color
    PLAYERS[websocket] = {
        "id": player_id,
        "x": random.randint(100, 700),
        "y": random.randint(100, 500),
        "color": [random.randint(80, 255) for _ in range(3)],
    }
    print(f"Player {player_id} joined. Total: {len(PLAYERS)}")

    try:
        async for message in websocket:
            data = json.loads(message)
            # Update this player's coordinates from their client
            if "x" in data and "y" in data:
                PLAYERS[websocket]["x"] = data["x"]
                PLAYERS[websocket]["y"] = data["y"]
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        # Remove player when they close the game
        del PLAYERS[websocket]
        print(f"Player {player_id} left. Total: {len(PLAYERS)}")

async def broadcast_state():
    """Sends all player positions to everyone 30 times per second."""
    while True:
        if PLAYERS:
            state = json.dumps(list(PLAYERS.values()))
            # Send to all connected players simultaneously
            await asyncio.gather(
                *[ws.send(state) for ws in list(PLAYERS.keys())],
                return_exceptions=True
            )
        await asyncio.sleep(1 / 30)  # 30 ticks per second

async def main():
    # Render assigns a port automatically via the PORT environment variable
    port = int(os.environ.get("PORT", 8765))
    
    # Start the 30 TPS broadcast loop in the background
    asyncio.create_task(broadcast_state())
    
    # Start the WebSocket server
    async with websockets.serve(handle_player, "0.0.0.0", port):
        print(f"Server running on port {port}")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    asyncio.run(main())
