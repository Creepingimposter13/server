import asyncio
import json
import os
import websockets

players = []

async def handle_client(websocket):
    print("Client connected!")
    try:
        # 1. RECEIVE: Loop automatically waits for incoming messages from the client
        async for message in websocket:
            players = []
            data = json.loads(message)
            print("Received from client:", data)
            
            players.append(data)




            # 2. SEND: Pack a dictionary into JSON and send it back
            reply = {"status": "ok", "echo": data.get("text", "")}
            await websocket.send(json.dumps(reply))




    except websockets.exceptions.ConnectionClosed:
        print("Client disconnected.")

async def main():
    # Render provides the PORT environment variable automatically
    port = int(os.environ.get("PORT", 8765))
    async with websockets.serve(handle_client, "0.0.0.0", port):
        print(f"Server running on port {port}")
        await asyncio.Future()  # Keep server running forever

if __name__ == "__main__":
    asyncio.run(main())
