"""Tuned figures for popular games, because store requirements say little about real speed.

Approximate, from public benchmarks and general knowledge. Not measured on your PC.
Corrections are welcome: change one line.

name: (need, cpu, cap, vram, upscaler)
  need     GPU score that gives 60 fps at 1080p High on Windows, no upscaling (RTX 3060 = 100)
  cpu      fps a Ryzen 5 3600 can feed the GPU
  cap      the game's own frame limit, or None
  vram     GB of video memory wanted at High
  upscaler the game has DLSS / FSR
"""
from .sources import title_key

_GAMES = {
    # heavy
    "Alan Wake 2": (135, 85, None, 8, True),
    "Black Myth: Wukong": (125, 85, None, 8, True),
    "Monster Hunter Wilds": (150, 60, None, 8, True),
    "Indiana Jones and the Great Circle": (110, 90, None, 8, True),
    "S.T.A.L.K.E.R. 2: Heart of Chornobyl": (130, 60, None, 8, True),
    "Silent Hill 2": (125, 80, None, 8, True),
    "The Elder Scrolls IV: Oblivion Remastered": (140, 65, None, 8, True),
    "Starfield": (125, 65, None, 8, True),
    "A Plague Tale: Requiem": (110, 80, None, 8, True),
    "The Last of Us Part I": (115, 75, None, 8, True),
    "Star Wars Jedi: Survivor": (115, 60, None, 8, True),
    "Hogwarts Legacy": (95, 70, None, 8, True),
    "Cyberpunk 2077": (83, 90, None, 6, True),
    "Red Dead Redemption 2": (88, 90, None, 6, True),
    "Kingdom Come: Deliverance II": (90, 80, None, 8, True),
    "Ghost of Tsushima DIRECTOR'S CUT": (80, 110, None, 6, True),
    "Horizon Forbidden West Complete Edition": (90, 95, None, 8, True),
    "Marvel's Spider-Man Remastered": (65, 90, None, 6, True),
    "God of War Ragnarök": (80, 100, None, 8, True),
    "God of War": (68, 100, None, 6, True),
    "The Witcher 3: Wild Hunt": (70, 80, None, 6, True),
    "The Witcher 3: Wild Hunt Remastered": (70, 80, None, 6, True),
    "Baldur's Gate 3": (68, 85, None, 6, True),
    "Elden Ring": (66, 100, 60, 6, False),
    "Elden Ring Nightreign": (70, 100, 60, 6, False),
    "Forza Horizon 5": (58, 120, None, 6, True),
    "Resident Evil 4": (70, 120, None, 8, True),
    "Helldivers 2": (100, 75, None, 8, True),
    "Marvel Rivals": (95, 90, None, 8, True),
    "Palworld": (80, 80, None, 6, True),
    "ARC Raiders": (80, 100, None, 8, True),
    "Battlefield 6": (75, 100, None, 8, True),
    # medium
    "Grand Theft Auto V Enhanced": (55, 100, None, 4, True),
    "Grand Theft Auto V Legacy": (45, 100, 180, 4, False),
    "The Elder Scrolls V: Skyrim Special Edition": (38, 100, None, 4, False),
    "Fallout 4": (42, 80, None, 4, False),
    "Sekiro: Shadows Die Twice": (58, 120, 60, 4, False),
    "DARK SOULS III": (50, 120, 60, 4, False),
    "Monster Hunter: World": (68, 80, None, 6, False),
    "Apex Legends": (50, 150, 300, 6, False),
    "Call of Duty: Warzone": (75, 110, None, 8, True),
    "PUBG: BATTLEGROUNDS": (55, 120, None, 6, True),
    "Fortnite": (48, 130, None, 4, True),
    "Rust": (75, 90, None, 6, True),
    "ARK: Survival Evolved": (80, 70, None, 6, False),
    "DayZ": (60, 80, None, 6, False),
    "Escape from Tarkov": (70, 65, None, 8, True),
    "Overwatch 2": (35, 180, 600, 4, True),
    "Rocket League": (16, 250, 250, 2, False),
    "Counter-Strike 2": (32, 190, None, 4, True),
    "Dota 2": (24, 140, 240, 2, True),
    "VALORANT": (15, 220, None, 2, False),
    "League of Legends": (10, 200, 240, 2, False),
    "Team Fortress 2": (12, 110, None, 1, False),
    "Left 4 Dead 2": (10, 220, 300, 1, False),
    "Portal 2": (10, 250, 300, 1, False),
    "Garry's Mod": (18, 90, None, 2, False),
    "Minecraft: Java Edition": (16, 150, None, 2, False),
    "Euro Truck Simulator 2": (38, 80, None, 4, True),
    "Cities: Skylines": (40, 60, None, 4, False),
    "Cities: Skylines II": (130, 50, None, 8, True),
    "Sid Meier's Civilization VI": (25, 100, None, 2, False),
    "The Sims 4": (20, 90, 200, 2, False),
    "Phasmophobia": (48, 100, None, 4, True),
    "Lethal Company": (25, 140, None, 2, False),
    "Satisfactory": (65, 70, None, 6, True),
    "Valheim": (50, 75, None, 4, False),
    "Subnautica": (40, 80, None, 4, False),
    "No Man's Sky": (55, 80, None, 4, True),
    "Deep Rock Galactic": (40, 110, None, 4, True),
    "Sea of Thieves": (45, 120, None, 4, True),
    # light
    "Stardew Valley": (3, 400, 60, 0.5, False),
    "Terraria": (3, 250, 60, 0.5, False),
    "Hollow Knight": (8, 300, None, 1, False),
    "Hollow Knight: Silksong": (10, 300, None, 1, False),
    "Hades": (18, 250, None, 2, False),
    "Hades II": (25, 220, None, 2, True),
    "Celeste": (3, 400, 60, 0.5, False),
    "Undertale": (2, 400, 30, 0.5, False),
    "Cuphead": (8, 300, 60, 1, False),
    "Balatro": (3, 400, None, 0.5, False),
    "Vampire Survivors": (6, 150, None, 1, False),
    "Among Us": (4, 250, None, 0.5, False),
    "Factorio": (8, 120, 60, 1, False),
    "RimWorld": (6, 100, None, 1, False),
    "Slay the Spire": (4, 300, None, 0.5, False),
    "Dead Cells": (8, 300, None, 1, False),
}

_BY_KEY = {title_key(k): v for k, v in _GAMES.items()}


def lookup(name):
    k = title_key(name)
    if k not in _BY_KEY:
        k = k.replace(" game of year edition", "").replace(" goty edition", "").replace(" complete edition", "")
    v = _BY_KEY.get(k)
    return dict(zip(("need", "cpu", "cap", "vram", "upscaler"), v)) if v else None
