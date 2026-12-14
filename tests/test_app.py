"""Offline tests: no network, no dependence on the PC running them."""
import os
import tempfile
import unittest
from unittest import mock

_tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = _tmp
os.environ["XDG_CACHE_HOME"] = _tmp

from protonrun import engine, hardware, sources, tui  # noqa: E402

PC = {"gpu": "NVIDIA GeForce RTX 3060", "cpu": "AMD Ryzen 5 5600", "threads": 12, "ram_gb": 16,
      "vram_gb": 12, "screen": "1920x1080", "vulkan": True}
GAME = {"name": "Test", "year": 2020, "reqs": {"recommended": {"gpu": 100, "cpu": 100, "ram": 16}},
        "protondb": {"tier": "gold"}}


def verdict(pc=PC, **game):
    return engine.estimate(pc, dict(GAME, **game))


class Hardware(unittest.TestCase):
    def test_names(self):
        self.assertEqual(hardware.gpu_score("AMD Radeon RX 6800 XT (RADV NAVI21)")[0], "rx 6800 xt")
        self.assertEqual(hardware.gpu_score("AMD Radeon Graphics (RADV PHOENIX)")[0], "780 m")
        self.assertEqual(hardware.gpu_score("Radeon RX 6800/6800 XT / RX 6900 XT", ambiguous=True)[0], "rx 6800")
        self.assertLess(hardware.gpu_score("RTX 3050 Laptop GPU")[1], hardware.gpu_score("RTX 3050")[1])
        self.assertTrue(hardware.cpu_score("13th Gen Intel(R) Core(TM) i5-13420H"))


class Engine(unittest.TestCase):
    def test_runs(self):
        r = verdict()
        self.assertEqual((r["verdict"], r["res"]), ("run", "1080p"))

    def test_games_differ(self):
        laptop = dict(PC, gpu="RTX 3050 6GB Laptop GPU", vram_gb=6)
        heavy = verdict(laptop, name="Cyberpunk 2077")
        light = verdict(laptop, name="Stardew Valley")
        self.assertEqual((light["preset"], light["fps"]), ("Max", 60))
        perf, qual = heavy["options"]["performance"], heavy["options"]["quality"]
        self.assertEqual(perf["preset"], "Low")
        self.assertIn(qual["preset"], ("High", "Max"))
        self.assertGreater(perf["fps"], qual["fps"])

    def test_small_unknown_game_is_light(self):
        small = {"minimum": {"storage": 0.5, "ram": 2}}
        self.assertLess(verdict(reqs=small)["need_gpu_score"], 20)

    def test_weak_pc(self):
        self.assertEqual(verdict(dict(PC, gpu="Intel HD Graphics 3000"))["verdict"], "nope")

    def test_borked(self):
        self.assertEqual(verdict(protondb={"tier": "borked"})["verdict"], "borked")

    def test_anticheat(self):
        ac = {"status": "Denied", "anticheats": ["BattlEye"]}
        self.assertEqual(verdict(anticheat=ac)["verdict"], "borked")
        self.assertEqual(verdict(anticheat=ac, single_player=True)["verdict"], "run")

    def test_fortnite(self):
        ac = {"status": "Running"}
        locked = dict(PC, security={"Secure Boot": True, "TPM 2.0": True})
        opened = dict(PC, security={"Secure Boot": False, "TPM 2.0": True})
        self.assertEqual(verdict(locked, name="Fortnite", anticheat=ac)["verdict"], "run")
        self.assertEqual(verdict(opened, name="Fortnite", anticheat=ac)["verdict"], "nope")

    def test_always_answers(self):
        r = engine.estimate({}, {"name": "?"})
        self.assertIn(r["verdict"], ("run", "nope", "borked"))
        self.assertTrue(r["preset"] and r["res"] and r["fps_bucket"])


class Sources(unittest.TestCase):
    def test_editions_stay_separate(self):
        out = sources.merge({"steam": [{"name": "BioShock", "stores": ["Steam"]},
                                       {"name": "BioShock Remastered", "stores": ["Steam"]}]}, "bioshock")
        self.assertEqual(len(out), 2)

    def test_addons_hidden(self):
        names = ["Rust", "Rust - Sunburn Pack", "The Jackbox Party Pack 3"]
        out = sources.merge({"steam": [{"name": n, "stores": ["Steam"]} for n in names]}, "rust")
        self.assertEqual([g["name"] for g in out], ["Rust", "The Jackbox Party Pack 3"])

    def test_abbreviations(self):
        self.assertEqual(sources.expand_query("GTA V"), "grand theft auto v")

    def test_wikitext(self):
        page = ("{{Infobox game/row/date|Windows|June 2, 2020}}\n|steam appid = \n"
                "{{System requirements\n|OSfamily = Windows\n|minCPU = Intel Core i3-540\n"
                "|minRAM = 4 GB\n|minGPU = Intel HD Graphics 4000\n}}\n")
        info = sources.parse_wikitext(page)
        self.assertEqual((info["year"], info["linux_native"]), (2020, False))
        self.assertNotIn("steam", info)
        self.assertEqual(info["reqs"]["minimum"]["ram"], 4)

    def test_offline(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            results, down = sources.search_all("portal")
            game = sources.game_details({"name": "Portal", "steam": "400"})
        self.assertEqual((results, len(down)), ([], 3))
        self.assertIn("Steam", game["failed"])


class Interface(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_answer(self):
        hit = {"name": "Test", "steam": "1", "stores": ["Steam"]}
        with mock.patch.object(tui, "scan_specs", return_value=PC), \
                mock.patch.object(tui, "search_all", return_value=([hit], [])), \
                mock.patch.object(tui, "game_details", return_value=dict(GAME, notes=[])):
            for size in ((100, 40), (60, 22)):
                app = tui.ProtonRun()
                async with app.run_test(size=size) as pilot:
                    await pilot.press(*"test")
                    await pilot.pause(0.8)
                    await pilot.press("enter")
                    await pilot.pause(0.3)
                    self.assertEqual(app.result["verdict"], "run")
                    before = app.result["goal"]
                    await pilot.press("f5")
                    self.assertNotEqual(app.result["goal"], before)
                    await pilot.press("f3", "pagedown", "f2")
                    await pilot.pause(0.2)
                    self.assertIsInstance(app.screen, tui.SpecsScreen)
                    await pilot.press("escape", "escape")
                    self.assertEqual(app.query_one("#q").value, "")


if __name__ == "__main__":
    unittest.main()
