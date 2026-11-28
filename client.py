import asyncio
import json
import ssl
import threading
import pygame
import websockets

# --- CHANGE THIS TO YOUR RENDER URL (use wss:// instead of https://) ---
SERVER_URL = "wss://://onrender.com"
# To test locally on your own PC first, comment the line above and use:
# SERVER_URL = "ws://localhost:8765"

WIDTH, HEIGHT = 800, 600
CUBE_SIZE = 40
SPEED = 300  # Pixels per second

# Shared data between the Pygame thread and Network thread
my_pos = {"x": 400.0, "y": 300.0}
other_players = []
connection_status = "Waking up server (can take ~45s on free tier)..."
is_connected = False

async def network_loop():
    global other_players, connection_status, is_connected

    # Bypass SSL certificate errors caused by school Wi-Fi filters
    ssl_context = None
    if SERVER_URL.startswith("wss://"):
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

    while True:
        try:
            async with websockets.connect(SERVER_URL, ssl=ssl_context) as ws:
                is_connected = True
                connection_status = "Connected!"

                async def send_loop():
                    while True:
                        await ws.send(json.dumps(my_pos))
                        await asyncio.sleep(1 / 30)

                async def receive_loop():
                    global other_players
                    async for message in ws:
                        other_players = json.loads(message)

                await asyncio.gather(send_loop(), receive_loop())

        except Exception as e:
            is_connected = False
            connection_status = "Connecting to server... (waking up)"
            await asyncio.sleep(2)  # Retry every 2 seconds

def start_network_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(network_loop())

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Multiplayer Cubes (WASD)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None, 32)

    # Start networking in a background thread so the window doesn't freeze
    threading.Thread(target=start_network_thread, daemon=True).start()

    running = True
    while running:
        dt = clock.tick(60) / 1000.0  # Delta time for smooth movement

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # WASD Movement
        keys = pygame.key.get_pressed()
        if keys[pygame.K_w]:
            my_pos["y"] -= SPEED * dt
        if keys[pygame.K_s]:
            my_pos["y"] += SPEED * dt
        if keys[pygame.K_a]:
            my_pos["x"] -= SPEED * dt
        if keys[pygame.K_d]:
            my_pos["x"] += SPEED * dt

        # Keep cube inside the window
        my_pos["x"] = max(0, min(WIDTH - CUBE_SIZE, my_pos["x"]))
        my_pos["y"] = max(0, min(HEIGHT - CUBE_SIZE, my_pos["y"]))

        # --- Drawing ---
        screen.fill((25, 25, 30))

        if not is_connected:
            # Show waiting message while Render wakes up
            text = font.render(connection_status, True, (255, 200, 80))
            rect = text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
            screen.blit(text, rect)
        else:
            # Draw all players from server data
            for p in other_players:
                pygame.draw.rect(
                    screen,
                    p["color"],
                    (int(p["x"]), int(p["y"]), CUBE_SIZE, CUBE_SIZE),
                    border_radius=6
                )
            # Draw your own local cube on top with a white border so you know which is yours
            pygame.draw.rect(
                screen,
                (255, 255, 255),
                (int(my_pos["x"]), int(my_pos["y"]), CUBE_SIZE, CUBE_SIZE),
                width=3,
                border_radius=6
            )

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
