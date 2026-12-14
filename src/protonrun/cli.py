"""Command line entry point."""
import argparse
import json
import sys

from . import __version__, config


def check(name, goal=None):
    from .engine import estimate
    from .sources import game_details, search_all
    from .specs import scan_specs
    results, down = search_all(name)
    if not results:
        print("No game found for %r.%s" % (name, " Offline: " + ", ".join(down) if down else ""))
        return 1
    game = game_details(results[0])
    r = estimate(config.apply(scan_specs(), config.load()), game, goal or config.load_goal())
    print("%s: %s" % (game["name"], {"run": "RUN", "nope": "WILL NOT RUN", "borked": "BORKED"}[r["verdict"]]))
    print("  %s" % r["reason"])
    for mode, o in r["options"].items():
        print("  %s %-11s %d fps target: %s | %s | ~%d fps%s" % (
            "*" if mode == r["goal"] else " ", mode.title(), o["target"], o["preset"], o["res"], o["fps"],
            "" if o["reached"] else " (misses target)"))
    print("  confidence: %s" % r["confidence"])
    for w in r["why"]:
        print("  - %s" % w)
    return 0


def selftest():
    from . import sources as s
    tests = (("Steam search", lambda: s.search_steam("portal 2")), ("GOG search", lambda: s.search_gog("witcher")),
             ("PCGamingWiki", lambda: s.search_pcgw("valorant")),
             ("PCGamingWiki page", lambda: s.pcgw_page("Valorant")),
             ("Steam details", lambda: s.game_details({"steam": "620"}).get("got_store_data")),
             ("ProtonDB", lambda: s.http_json("https://www.protondb.com/api/v1/reports/summaries/620.json", ttl=0)),
             ("Anti-cheat list", lambda: (s.anticheat_for("1172470", "Apex Legends") or {}).get("source")
              == "AreWeAntiCheatYet"))
    bad = 0
    for label, fn in tests:
        try:
            ok = bool(fn())
            detail = "" if ok else " (empty answer)"
        except Exception as e:
            ok, detail = False, " (%s)" % e
        bad += not ok
        print("  %s  %s%s" % ("OK  " if ok else "FAIL", label, detail))
    return 1 if bad else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="protonrun", description="Can my Linux PC run this game?")
    p.add_argument("game", nargs="*", help="start with this search")
    p.add_argument("--check", metavar="NAME", help="print the answer for one game and exit")
    p.add_argument("--goal", choices=("performance", "quality"),
                   help="performance = hold 60 fps, quality = best picture at 30 fps")
    p.add_argument("--specs", action="store_true", help="print the detected specs and exit")
    p.add_argument("--selftest", action="store_true", help="test that the game websites answer")
    p.add_argument("--version", action="version", version="protonrun " + __version__)
    a = p.parse_args(argv)
    if a.specs:
        from .specs import scan_specs
        print(json.dumps(scan_specs(), indent=2))
        sys.exit(0)
    if a.selftest:
        sys.exit(selftest())
    if a.check:
        sys.exit(check(a.check, a.goal))
    from .tui import ProtonRun
    if a.goal:
        config.save_goal(a.goal)
    ProtonRun(" ".join(a.game)).run()
