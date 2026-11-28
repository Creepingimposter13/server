import asyncio
import json
import ssl
import threading
import pygame
import websockets

SERVER_URL = "wss://://onrender.com"

WIDTH, HEIGHT = 900, 600
CUBE_SIZE = 36
MOVE_SPEED = 340
GRAVITY = 1500
JUMP_FORCE = -620
SPAWN_X, SPAWN_Y = 80.0, 420.0

# --- LEVEL DESIGN (x, y, width, height) ---
PLATFORMS = [
    (0, 500, 450, 100),       # Starting floor
    (520, 440, 160, 25),      # Jump 1
    (750, 370, 160, 25),      # Jump 2
    (980, 300, 180, 25),      # Jump 3
    (1230, 380, 220, 25),     # Drop platform
    (1520, 320, 140, 25),     # Small gap
    (1730, 250, 140, 25),     # High jump
    (1950, 420, 350, 30),     # Long run with lava in the middle
    (2380, 350, 150, 25),     # Climb 1
    (2600, 280, 150, 25),     # Climb 2
    (2820, 210, 150, 25),     # Final leap
    (3050, 260, 300, 340),    # Finish platform
]

# Red lava hazards (touching these sends you back to spawn)
LAVA = [
    (2080, 405, 80, 15),      # Lava block on the long run
]

# Golden finish zone
FINISH_RECT = pygame.Rect(3220, 170, 45, 90)

# Shared network state
player_name = ""
my_pos = {"x": SPAWN_X, "y": SPAWN_Y, "name": "Player", "won": False}
other_players = []
winner_name = None
current_round = 1
connection_status = "Waking up server (can take ~45s on free tier)..."
is_connected = False

async def network_loop():
    global other_players, connection_status, is_connected, winner_name, current_round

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
                        my_pos["won"] = False  # Reset trigger after sending
                        await asyncio.sleep(1 / 30)

                async def receive_loop():
                    global other_players, winner_name, current_round
                    async for message in ws:
                        state = json.loads(message)
                        other_players = state.get("players", [])
                        winner_name = state.get("winner")
                        current_round = state.get("round", 1)

                await asyncio.gather(send_loop(), receive_loop())

        except Exception:
            is_connected = False
            connection_status = "Connecting to server... (waking up)"
            await asyncio.sleep(2)

def start_network_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(network_loop())

def ask_name_screen(screen, font, big_font):
    name_input = ""
    clock = pygame.time.Clock()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN and name_input.strip():
                    return name_input.strip()
                elif event.key == pygame.K_BACKSPACE:
                    name_input = name_input[:-1]
                elif len(name_input) < 15 and event.unicode.isprintable():
                    name_input += event.unicode

        screen.fill((22, 24, 32))
        title = big_font.render("PARKOUR RACE", True, (100, 220, 255))
        prompt = font.render("Type your name and press ENTER:", True, (230, 230, 230))
        typed = big_font.render(name_input + "|", True, (255, 220, 90))

        screen.blit(title, title.get_rect(center=(WIDTH // 2, 180)))
        screen.blit(prompt, prompt.get_rect(center=(WIDTH // 2, 270)))
        screen.blit(typed, typed.get_rect(center=(WIDTH // 2, 330)))
        pygame.display.flip()
        clock.tick(60)

def main():
    global player_name
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Multiplayer Parkour Race")
    clock = pygame.time.Clock()
    name_font = pygame.font.SysFont(None, 24)
    ui_font = pygame.font.SysFont(None, 32)
    big_font = pygame.font.SysFont(None, 64)

    # 1. Ask for player name first
    player_name = ask_name_screen(screen, ui_font, big_font)
    my_pos["name"] = player_name

    # 2. Start background network thread
    threading.Thread(target=start_network_thread, daemon=True).start()

    platform_rects = [pygame.Rect(*p) for p in PLATFORMS]
    lava_rects = [pygame.Rect(*l) for l in LAVA]

    vel_y = 0.0
    on_ground = False
    last_round = 1

    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)  # Cap dt so lag spikes don't clip through floors

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # Check if server started a new round after a win
        if current_round != last_round:
            last_round = current_round
            my_pos["x"], my_pos["y"] = SPAWN_X, SPAWN_Y
            vel_y = 0.0

        if is_connected:
            keys = pygame.key.get_pressed()
            dx = 0.0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx -= MOVE_SPEED * dt
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx += MOVE_SPEED * dt
            if (keys[pygame.K_w] or keys[pygame.K_SPACE] or keys[pygame.K_UP]) and on_ground:
                vel_y = JUMP_FORCE
                on_ground = False

            # Horizontal movement & platform collisions
            my_pos["x"] += dx
            player_rect = pygame.Rect(int(my_pos["x"]), int(my_pos["y"]), CUBE_SIZE, CUBE_SIZE)
            for plat in platform_rects:
                if player_rect.colliderect(plat):
                    if dx > 0:
                        player_rect.right = plat.left
                    elif dx < 0:
                        player_rect.left = plat.right
                    my_pos["x"] = float(player_rect.x)

            # Vertical movement (gravity) & platform collisions
            vel_y += GRAVITY * dt
            my_pos["y"] += vel_y * dt
            player_rect.y = int(my_pos["y"])
            on_ground = False
            for plat in platform_rects:
                if player_rect.colliderect(plat):
                    if vel_y > 0:
                        player_rect.bottom = plat.top
                        vel_y = 0.0
                        on_ground = True
                    elif vel_y < 0:
                        player_rect.top = plat.bottom
                        vel_y = 0.0
                    my_pos["y"] = float(player_rect.y)

            # Fall off map or touch red lava -> respawn at start
            if my_pos["y"] > HEIGHT + 100 or any(player_rect.colliderect(l) for l in lava_rects):
                my_pos["x"], my_pos["y"] = SPAWN_X, SPAWN_Y
                vel_y = 0.0

            # Reach the golden finish flag -> claim victory!
            if player_rect.colliderect(FINISH_RECT) and winner_name is None:
                my_pos["won"] = True

        # --- SCROLLING CAMERA ---
        camera_x = int(my_pos["x"] - WIDTH // 3)

        # --- DRAWING ---
        screen.fill((24, 27, 38))

        if not is_connected:
            text = ui_font.render(connection_status, True, (255, 200, 80))
            screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        else:
            # Parallax scrolling background grid (moves at half camera speed for depth)
            grid_spacing = 120
            offset_x = -(camera_x // 2) % grid_spacing
            for gx in range(offset_x, WIDTH, grid_spacing):
                pygame.draw.line(screen, (34, 38, 52), (gx, 0), (gx, HEIGHT), 2)

            # Draw platforms
            for plat in platform_rects:
                pygame.draw.rect(screen, (75, 85, 110), plat.move(-camera_x, 0), border_radius=4)
                pygame.draw.rect(screen, (110, 125, 160), (plat.x - camera_x, plat.y, plat.width, 6))

            # Draw lava hazards
            for lava in lava_rects:
                pygame.draw.rect(screen, (235, 60, 60), lava.move(-camera_x, 0), border_radius=3)

            # Draw golden finish flag
            flag_screen = FINISH_RECT.move(-camera_x, 0)
            pygame.draw.rect(screen, (255, 215, 0), flag_screen, border_radius=6)
            goal_lbl = name_font.render("FINISH", True, (255, 215, 0))
            screen.blit(goal_lbl, goal_lbl.get_rect(center=(flag_screen.centerx, flag_screen.top - 16)))

            # Draw all players + floating names above them
            my_color = (90, 200, 255)
            for p in other_players:
                if p.get("name") == player_name and abs(p["x"] - my_pos["x"]) < 80:
                    my_color = p["color"]
                    continue
                px, py = int(p["x"] - camera_x), int(p["y"])
                pygame.draw.rect(screen, p["color"], (px, py, CUBE_SIZE, CUBE_SIZE), border_radius=6)
                lbl = name_font.render(p.get("name", "Player"), True, (230, 230, 230))
                screen.blit(lbl, lbl.get_rect(center=(px + CUBE_SIZE // 2, py - 14)))

            # Draw local player on top with white border + name
            mx, my = int(my_pos["x"] - camera_x), int(my_pos["y"])
            pygame.draw.rect(screen, my_color, (mx, my, CUBE_SIZE, CUBE_SIZE), border_radius=6)
            pygame.draw.rect(screen, (255, 255, 255), (mx, my, CUBE_SIZE, CUBE_SIZE), width=3, border_radius=6)
            my_lbl = name_font.render(player_name, True, (255, 255, 255))
            screen.blit(my_lbl, my_lbl.get_rect(center=(mx + CUBE_SIZE // 2, my - 14)))

            # Winner announcement banner
            if winner_name:
                banner = big_font.render(f"{winner_name} WINS!", True, (255, 225, 70))
