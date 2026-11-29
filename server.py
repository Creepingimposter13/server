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
