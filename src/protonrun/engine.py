"""Turn specs + game data into: run / will not run / borked, settings, resolution, fps."""
import re

from .games import lookup
from .hardware import GPUS, cpu_score, gpu_score, is_integrated

PRESETS = [("Low", 0.55), ("Medium", 0.75), ("High", 1.0), ("Max", 1.3)]
RESES = [("1080p", 1920, 1.0), ("2K", 2560, 1.65), ("4K", 3840, 3.2)]
GOALS = {"performance": 60, "quality": 30}  # frame rate each mode must hold


def year_need(year):
    """Typical 'recommended' GPU / CPU score for a game from this year."""
    y = max(2004, min(2027, year or 2020))
    pts = [(2004, 3, 15), (2008, 6, 25), (2010, 12, 35), (2012, 20, 45), (2014, 35, 55), (2016, 55, 65),
           (2018, 70, 75), (2020, 85, 90), (2022, 100, 105), (2024, 118, 120), (2026, 132, 130), (2027, 138, 135)]
    for (y0, g0, c0), (y1, g1, c1) in zip(pts, pts[1:]):
        if y0 <= y <= y1:
            f = (y - y0) / (y1 - y0)
            return g0 + (g1 - g0) * f, c0 + (c1 - c0) * f
    return 100, 100


def lightness(mn, rc):
    """How demanding a game with no named GPU is, compared with a big game of its year (0-1)."""
    size = rc.get("storage") or mn.get("storage")
    if (mn.get("vram_mb") or 9999) <= 512:
        return 0.08
    if not size:
        return 1.0
    return 0.1 if size < 2 else 0.25 if size < 8 else 0.55 if size < 20 else 1.0


def choose(grid, screen_w, target):
    """Best picture that holds the target frame rate -> (resolution, preset, reached)."""
    enough = target * 0.95
    for rn, rw, _ in reversed(RESES):
        if rw > max(1920, screen_w):
            continue
        ok = [p for p, _ in PRESETS if grid[(rn, p)] >= enough]
        if ok and (rn == "1080p" or ok[-1] != "Low"):
            return rn, ok[-1], True
    return "1080p", "Low", False


def user_gpu(specs, why):
    text = specs.get("gpu") or ""
    gs = gpu_score(text)
    if gs:
        key, score = gs
        # a laptop card whose name does not say "Laptop"
        if (specs.get("laptop") and key.startswith(("rtx", "gtx", "rx")) and score == GPUS.get(key)
                and not specs.get("gpu_is_manual")):
            score *= 0.85
        return key, score, True
    vram = specs.get("vram_gb") or 0
    score = 100 if vram >= 12 else 75 if vram >= 8 else 55 if vram >= 6 else 40 if vram >= 4 else 20 if vram else 12
    why.append("GPU model not recognised, so it was guessed from its memory. Press F2 to type it in.")
    return "unknown", float(score), False


def estimate(specs, game, goal="performance"):
    why = list(game.get("notes") or [])
    conf = 3.0
    gpu_key, user_g, known = user_gpu(specs, why)
    if not known:
        conf -= 1
    if specs.get("on_battery"):
        user_g *= 0.7
        why.append("You are on battery. Plug in for full speed.")
    cs = cpu_score(specs.get("cpu") or "", specs.get("threads"))
    ram = float(specs.get("ram_gb") or 0)
    vram = specs.get("vram_gb")
    year = game.get("year")
    rq = game.get("reqs") or {}
    mn, rc = rq.get("minimum") or {}, rq.get("recommended") or {}
    yg, yc = year_need(year)

    if game.get("failed"):
        conf -= 0.5 if game.get("got_store_data") else 1.5
        why.append("Could not reach %s, so this guess uses less data." % ", ".join(game["failed"]))

    tuned = lookup(game.get("name"))
    if tuned:
        need_g = tuned["need"]
    elif rc.get("gpu"):
        need_g = max(rc["gpu"], mn.get("gpu") or 0)
    elif mn.get("gpu"):
        need_g = mn["gpu"] * 1.8
        conf -= 0.5
    else:
        need_g = yg * lightness(mn, rc)
        conf -= 1
        why.append("No GPU listed for this game, so it was guessed from its size and release year (%s)."
                   % (year or "unknown"))
    need_c = rc.get("cpu") or (mn["cpu"] * 1.6 if mn.get("cpu") else yc)
    min_g = min(mn.get("gpu") or need_g * 0.5, need_g)
    min_ram = mn.get("ram")
    need_ram = rc.get("ram") or (min_ram * 1.5 if min_ram else None)

    native = bool(game.get("linux_native"))
    layer = 1.0 if native else (0.9 if "nvidia" in (specs.get("gpu") or "").lower() else 0.95)
    user_c = cs[1] if cs else 80.0
    if tuned:
        cpu_cap = tuned["cpu"] * (user_c / 100) ** 0.8
    else:
        cpu_cap = 95 * (user_c / need_c) ** 0.8 / max(0.25, lightness(mn, rc) if not rc.get("gpu") else 1)
    cpu_cap *= 1.0 if native else 0.95
    cap = tuned and tuned["cap"]
    want_vram = tuned["vram"] if tuned else 6
    short_vram = bool(vram and vram < want_vram and not is_integrated(gpu_key))

    grid, raw = {}, {}
    for rn, _, rcost in RESES:
        for pn, pcost in PRESETS:
            fps = 60 * (user_g / need_g) / (pcost * rcost) * layer
            if short_vram and (rn != "1080p" or pn in ("High", "Max")):
                fps *= 0.85 if vram >= want_vram * 0.66 else 0.65
            if ram and need_ram and ram < need_ram and pn in ("High", "Max"):
                fps *= 0.8
            raw[(rn, pn)] = fps
            grid[(rn, pn)] = round(min(fps, cpu_cap, cap or 999))

    try:
        screen_w = int(str(specs.get("screen") or "1920x1080").lower().split("x")[0])
    except ValueError:
        screen_w = 1920
    options = {}
    for mode, target in GOALS.items():
        rn, pn, reached = choose(grid, screen_w, target)
        options[mode] = {"res": rn, "preset": pn, "fps": grid[(rn, pn)], "reached": reached, "target": target}
    goal = goal if goal in GOALS else "performance"
    chosen = options[goal]
    pick = (chosen["res"], chosen["preset"])
    fps = grid[pick]
    bucket = ">120 fps" if fps >= 120 else ">60 fps" if fps >= 57 else ">30 fps" if fps >= 29 else "<30 fps"

    if cap and raw[pick] > cap:
        why.append("The game itself is limited to %d fps." % cap)
    elif cpu_cap < raw[pick] * 0.9:
        why.append("Your CPU is the limit here (about %d fps at most)." % round(cpu_cap))
    if not chosen["reached"]:
        why.append("Even Low is unlikely to hold %d fps." % chosen["target"])
    if tuned and tuned["upscaler"] and re.search(r"rtx|rx [5-9]|arc", gpu_key) and fps < chosen["target"] * 1.25:
        why.append("Turn on DLSS / FSR (Quality) for roughly 30% more fps. It is not counted above.")
    if tuned:
        why.append("Uses figures tuned for this game.")

    verdict, reason, verdict_conf = judge(specs, game, why, native)
    if verdict == "run":
        if user_g < min_g * 0.5 or grid[("1080p", "Low")] < 20:
            verdict, reason = "nope", "Your GPU is far below the minimum for this game."
        elif min_ram and ram and ram < min_ram * 0.75:
            verdict, reason = "nope", "Not enough RAM (%g GB, needs %g GB)." % (ram, min_ram)
        else:
            conf -= verdict_conf
            if grid[("1080p", "Low")] < 30:
                reason += " Expect low fps."
            if min_ram and ram and ram < min_ram:
                why.append("RAM is below the minimum (%g GB vs %g GB). Expect stutter." % (ram, min_ram))
    if not specs.get("vulkan") and not native:
        why.append("No Vulkan driver found. Proton needs it: install your GPU's Vulkan driver.")
    mv = re.match(r"(\d+\.\d+)", specs.get("mesa") or "")
    if mv and year and year >= 2023 and float(mv.group(1)) < 23.1:
        why.append("Your Mesa driver (%s) is old for new games. Update it." % specs["mesa"])

    return {"verdict": verdict, "reason": reason, "preset": pick[1], "res": pick[0], "fps_bucket": bucket,
            "fps": fps, "why": why, "goal": goal, "options": options,
            "confidence": "High" if conf >= 2.5 else "Medium" if conf >= 1.5 else "Low",
            "grid": [[rn] + [grid[(rn, p)] for p, _ in PRESETS] for rn, _, _ in RESES],
            "presets": [p for p, _ in PRESETS],
            "your_gpu": gpu_key, "your_gpu_score": round(user_g), "need_gpu_score": round(need_g),
            "layer": "native Linux" if native else "Proton"}


def judge(specs, game, why, native):
    """Does the software side work, ignoring speed? -> (verdict, reason, confidence penalty)"""
    name = (game.get("name") or "").lower()
    pdb = game.get("protondb") or {}
    tier = (pdb.get("trending") or "").lower()
    if tier in ("", "pending"):
        tier = (pdb.get("tier") or "").lower()
    ac = game.get("anticheat") or {}
    status = ac.get("status")
    cheats = ", ".join(ac.get("anticheats") or []) or "anti-cheat"

    if native:
        why.insert(0, "Has a native Linux version.")
        return "run", "Native Linux game.", 0

    if name.startswith("roblox"):
        why.append("Install Sober (flatpak: org.vinegarhq.Sober). It is unofficial, and not Proton.")
        return "run", "Runs through Sober, not through Proton.", 0.5

    if name.startswith("fortnite") and status in ("Running", "Supported"):
        return fortnite(specs, why)

    if status in ("Denied", "Broken"):
        if game.get("single_player") and tier in ("platinum", "gold", "silver"):
            why.append("Online mode will NOT work: %s blocks Linux." % cheats)
            return "run", "Single-player works. Online play is blocked on Linux.", 0
        return "borked", "%s blocks Linux, so you cannot play it online." % (cheats[0].upper() + cheats[1:]), 0

    if tier == "borked":
        return "borked", "ProtonDB players report it does not work on Linux.", 0
    if status == "Planned":
        why.append("Anti-cheat support is only planned. Online play may not work.")
    elif status == "Running":
        why.append("Has %s. It works now, but the developer can block Linux at any time." % cheats)

    if tier in ("platinum", "gold", "native"):
        return "run", "ProtonDB: %s. Should work out of the box." % tier.title(), 0
    if tier == "silver":
        return "run", "ProtonDB: Silver. Runs with small issues; try GE-Proton if needed.", 0
    if tier == "bronze":
        return "run", "ProtonDB: Bronze. Needs tweaks; read the ProtonDB reports first.", 0.5
    return "run", "No ProtonDB reports. Most games run, so this is a guess.", 1


def fortnite(specs, why):
    """Fortnite's Linux beta (Dec 2026) needs a locked-down, signed boot chain."""
    why.append("Linux support is a beta. Install the Windows build with Epic's launcher.")
    if re.search(r"steam ?deck|custom (apu|gpu) 0[49]", (specs.get("cpu") or "") + (specs.get("gpu") or ""), re.I):
        return "nope", "Steam Deck is not supported by Fortnite's Linux anti-cheat.", 0
    if specs.get("avx512") is False:
        why.append("One community report says an AVX-512 CPU is also needed (unconfirmed). Yours has none.")
    checks = specs.get("security") or {}
    missing = [k for k, v in checks.items() if v is False]
    unsure = [k for k, v in checks.items() if v is None]
    if unsure:
        why.append("Could not check: %s. Verify these yourself." % ", ".join(unsure))
    if missing:
        why.append("Easy Anti-Cheat for Linux needs all of these; see your distro's wiki to enable them.")
        return "nope", "Not yet: your system is missing %s." % ", ".join(missing), 0
    doubt = 1.5 if specs.get("avx512") is False else 1
    return "run", "Your system passes the anti-cheat checks that could be read.", doubt
