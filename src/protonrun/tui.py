"""The terminal interface: a search bar, a list of games, and one answer card."""
import webbrowser

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.theme import Theme
from textual.widgets import Button, Footer, Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from . import config
from .engine import estimate
from .sources import game_details, search_all
from .specs import scan_specs

THEME = Theme(name="protonrun", primary="#e63946", secondary="#3d5bab", accent="#ff5c6a",
              background="#0b1633", surface="#13224a", panel="#1c3063", foreground="#eef2ff",
              success="#3ddc97", warning="#ffb020", error="#ff5c6a", dark=True)
MUTE, OK, WARN, BAD = "#9fb0d9", "#3ddc97", "#ffb020", "#ff5c6a"

GLYPHS = {
    "R": ("████ ", "█   █", "████ ", "█  █ ", "█   █"), "U": ("█   █", "█   █", "█   █", "█   █", " ███ "),
    "N": ("█   █", "██  █", "█ █ █", "█  ██", "█   █"), "O": (" ███ ", "█   █", "█   █", "█   █", " ███ "),
    "W": ("█   █", "█   █", "█ █ █", "██ ██", "█   █"), "I": ("███", " █ ", " █ ", " █ ", "███"),
    "L": ("█    ", "█    ", "█    ", "█    ", "█████"), "T": ("█████", "  █  ", "  █  ", "  █  ", "  █  "),
    "B": ("████ ", "█   █", "████ ", "█   █", "████ "), "K": ("█   █", "█  █ ", "███  ", "█  █ ", "█   █"),
    "E": ("█████", "█    ", "████ ", "█    ", "█████"), "D": ("████ ", "█   █", "█   █", "█   █", "████ "),
    " ": ("  ",) * 5,
}
VERDICTS = {"run": ("RUN", "RUN", OK), "nope": ("WILL NOT RUN", "WILL NOT RUN", WARN),
            "borked": ("BORKED", "BORKED", BAD)}
LOGO = ("█▀█ █▀█ █▀█ ▀█▀ █▀█ █▄ █ █▀█ █ █ █▄ █",
        "█▀▀ █▀▄ █▄█  █  █▄█ █ ▀█ █▀▄ █▄█ █ ▀█")


def big(text):
    return ["  ".join(GLYPHS[c][row] for c in text) for row in range(5)]


def meter(filled, total, color):
    t = Text()
    t.append("■ " * filled, color)
    t.append("□ " * (total - filled), "#2a3f78")
    return t


class Banner(Static):
    """The verdict in big letters, or plain letters when the terminal is too narrow."""
    verdict = "run"

    def render(self):
        label, plain, color = VERDICTS[self.verdict]
        lines = big(label)
        if len(lines[0]) > self.content_size.width or self.app.size.height < 30:
            return Text(" %s " % plain, style="bold %s reverse" % color, justify="center")
        return Text("\n".join(lines), style=color, justify="center")


class SpecsScreen(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "Close"), Binding("f2", "dismiss", "Close")]
    LABELS = {"gpu": ("GPU", "RTX 3060"), "cpu": ("CPU", "Ryzen 5 5600"), "ram_gb": ("RAM (GB)", "16"),
              "vram_gb": ("VRAM (GB)", "8"), "screen": ("Screen", "2560x1440")}

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="specbox"):
            yield Label("Your PC", classes="heading")
            yield Static(id="spectable")
            yield Label("Something wrong? Type the right value (empty = detected).", classes="mute")
            for key, (label, example) in self.LABELS.items():
                with Horizontal(classes="field"):
                    yield Label(label, classes="fieldname")
                    yield Input(self.app.fixes.get(key, ""), placeholder="e.g. " + example, id="fix_" + key,
                                compact=True)
            with Horizontal(id="specbuttons"):
                yield Button("Save", variant="primary", id="save")
                yield Button("Scan again", id="rescan")
                yield Button("Close", id="close")

    def on_mount(self):
        self.fill()

    def fill(self):
        specs = self.app.specs
        if specs is None:
            self.query_one("#spectable", Static).update(Text("Still scanning…", MUTE))
            return
        s = config.apply(specs, self.app.fixes)
        gb = lambda v: "%g GB" % v if v else "shared / unknown"
        rows = [("GPU", s.get("gpu")), ("VRAM", gb(s.get("vram_gb"))), ("Driver", s.get("gpu_driver")),
                ("Vulkan", "yes" if s.get("vulkan") else "NOT found"),
                ("CPU", "%s (%sc/%st)" % (s.get("cpu"), s.get("cores"), s.get("threads"))),
                ("RAM", gb(s.get("ram_gb"))), ("Screen", s.get("screen") or "unknown"),
                ("System", "%s · %s" % (s.get("distro"), s.get("kernel"))), ("Desktop", s.get("desktop") or "unknown"),
                ("Power", ("Laptop" if s.get("laptop") else "Desktop PC")
                 + (", on battery" if s.get("on_battery") else "")
                 + (", " + s["power_profile"] if s.get("power_profile") else "")),
                ("Proton", ", ".join(s.get("proton") or []) or "none found"),
                ("Tools", ", ".join(s.get("tools") or []) or "none found"),
                ("Anti-cheat ready", ", ".join(
                    "%s %s" % ("✔" if v else "?" if v is None else "✘", k)
                    for k, v in (s.get("security") or {}).items()))]
        t = Table.grid(padding=(0, 2))
        t.add_column(style=MUTE, no_wrap=True)
        t.add_column(overflow="fold")
        for a, b in rows:
            t.add_row(a, Text(str(b)))
        self.query_one("#spectable", Static).update(t)

    def on_input_submitted(self):
        self.save()

    def save(self):
        fixes = {k: self.query_one("#fix_" + k, Input).value.strip() for k in self.LABELS}
        self.app.fixes = {k: v for k, v in fixes.items() if v}
        if not config.save(self.app.fixes):
            self.app.notify("Could not write the config file; kept for this session.", severity="warning")
        self.dismiss()

    def on_button_pressed(self, event):
        if event.button.id == "save":
            self.save()
        elif event.button.id == "rescan":
            self.app.specs = None
            self.fill()
            self.app.scan()
        else:
            self.dismiss()


class ProtonRun(App):
    TITLE = "ProtonRun"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Screen { align-horizontal: center; }
    #main { width: 100%; max-width: 92; padding: 0 2; }
    #logo { height: auto; margin-top: 1; text-align: center; }
    .short #logo { margin-top: 0; }
    #q { border: tall $secondary; margin-top: 1; background: $surface; }
    .short #q { margin-top: 0; }
    #q:focus { border: tall $primary; }
    #status { height: 1; color: #9fb0d9; padding: 0 1; }
    #list { height: auto; max-height: 1fr; border: round $secondary; background: $surface; padding: 0 1; }
    #list > .option-list--option-highlighted { background: $primary; color: white; text-style: bold; }
    #card { height: 1fr; scrollbar-size-vertical: 1; }
    #gname { text-align: center; text-style: bold; height: auto; margin-bottom: 1; }
    #banner { height: auto; width: 100%; text-align: center; }
    #reason { text-align: center; height: auto; margin: 1 0; }
    #chips { height: auto; }
    .chip { width: 1fr; height: auto; border: round $secondary; border-title-color: #9fb0d9;
            border-title-align: center; content-align: center middle; text-align: center; background: $surface; }
    .dim .chip { opacity: 55%; }
    .narrow #chips { layout: vertical; }
    .narrow .chip { width: 100%; }
    #modes { height: auto; margin-top: 1; text-align: center; }
    #why { height: auto; margin-top: 1; padding: 0 1; }
    #details { height: auto; margin-top: 1; border-top: solid $secondary; padding: 1 1 0 1; }
    .hidden { display: none; }
    SpecsScreen { align: center middle; background: $background 70%; }
    #specbox { width: 90%; max-width: 84; height: auto; max-height: 95%; border: round $primary;
               background: $surface; padding: 1 2; }
    .heading { text-style: bold; color: $accent; }
    .mute { color: #9fb0d9; margin-top: 1; }
    .field { height: 1; margin-top: 0; }
    .fieldname { width: 12; }
    .field Input { width: 1fr; background: $background; }
    #specbuttons { height: auto; margin-top: 1; }
    #specbuttons Button { margin-right: 2; }
    """
    BINDINGS = [
        Binding("escape", "back", "New search"),
        Binding("f2", "specs", "My specs"),
        Binding("f3", "details", "Details"),
        Binding("f4", "open", "Open ProtonDB"),
        Binding("f5", "goal", "60/30 fps"),
        Binding("down", "move(1)", "Down", show=False, priority=True),
        Binding("up", "move(-1)", "Up", show=False, priority=True),
        Binding("pagedown", "page(1)", "Page down", show=False),
        Binding("pageup", "page(-1)", "Page up", show=False),
        Binding("ctrl+q", "quit", "Quit", priority=True),
    ]

    def __init__(self, query=""):
        super().__init__()
        self.initial = query
        self.specs = None
        self.fixes = config.load()
        self.goal = config.load_goal()
        self.results = []
        self.game = None
        self.result = None
        self.picked = ""  # text placed in the search box by picking a game
        self._timer = None

    def compose(self) -> ComposeResult:
        with Vertical(id="main"):
            yield Static(id="logo")
            yield Input(placeholder="🔍  Search a game…", id="q")
            yield Static(id="status")
            yield OptionList(id="list", classes="hidden")
            with VerticalScroll(id="card", classes="hidden", can_focus=False):
                yield Static(id="gname")
                yield Banner(id="banner")
                yield Static(id="reason")
                with Horizontal(id="chips"):
                    for i, title in (("preset", "Settings"), ("res", "Resolution"), ("fps", "Frame rate")):
                        chip = Static(id=i, classes="chip")
                        chip.border_title = title
                        yield chip
                yield Static(id="modes")
                yield Static(id="why")
                yield Static(id="details", classes="hidden")
        yield Footer()

    def on_mount(self):
        self.register_theme(THEME)
        self.theme = "protonrun"
        q = self.query_one("#q", Input)
        q.focus()
        self.fit()
        self.scan()
        if self.initial:
            q.value = self.initial

    def on_resize(self):
        self.call_after_refresh(self.fit)

    def fit(self):
        w, h = self.size
        screen = self.screen_stack[0]
        screen.set_class(w < 52, "narrow")
        screen.set_class(h < 30, "short")
        logo = Text(justify="center")
        if h < 30 or w < 46:
            logo.append("Proton", "bold")
            logo.append("Run", "bold " + BAD)
        else:
            for i, line in enumerate(LOGO):
                logo.append(line[:23], "bold #eef2ff")
                logo.append(line[23:] + "\n", "bold " + BAD)
            logo.append("Can my Linux PC run this game?", MUTE)
        screen.query_one("#logo", Static).update(logo)

    def status(self, text, color=MUTE):
        self.screen_stack[0].query_one("#status", Static).update(Text(text, color))

    def show(self, which):
        root = self.screen_stack[0]
        root.query_one("#list").set_class(which != "list", "hidden")
        root.query_one("#card").set_class(which != "card", "hidden")

    # -------------------------------------------------------------- specs
    @work(thread=True, exclusive=True, group="specs")
    def scan(self):
        specs = scan_specs()
        self.call_from_thread(self.scanned, specs)

    def scanned(self, specs):
        self.specs = specs
        if isinstance(self.screen, SpecsScreen):
            self.screen.fill()
        elif self.game:
            self.answer()
        elif not self.results:
            self.status("Ready · %s" % specs.get("gpu", "unknown GPU")[:60])

    # -------------------------------------------------------------- search
    def on_input_changed(self, event):
        if event.input.id != "q" or event.value == self.picked:
            return
        self.picked = ""
        if self._timer:
            self._timer.stop()
        self.workers.cancel_group(self, "search")
        self.workers.cancel_group(self, "check")
        self.game, self.results = None, []
        query = event.value.strip()
        if len(query) < 2:
            self.show("none")
            self.status("Type at least 2 letters")
            return
        self.status("Searching…")
        self._timer = self.set_timer(0.4, lambda: self.search(query))

    @work(thread=True, exclusive=True, group="search")
    def search(self, query):
        results, down = search_all(query)
        self.call_from_thread(self.found, query, results, down)

    def found(self, query, results, down):
        q = self.screen_stack[0].query_one("#q", Input)
        if q.value.strip() != query or self.game:
            return
        self.results = results
        lst = self.screen_stack[0].query_one("#list", OptionList)
        lst.clear_options()
        for i, g in enumerate(results):
            row = Text(g["name"], no_wrap=True, overflow="ellipsis")
            if g.get("year"):
                row.append("  %s" % g["year"], MUTE)
            if g.get("linux"):
                row.append("  Linux", OK)
            if g.get("stores"):
                row.append("  " + " · ".join(g["stores"]), MUTE)
            lst.add_option(Option(row, id=str(i)))
        offline = "  (offline: %s)" % ", ".join(down) if down else ""
        if results:
            lst.highlighted = 0
            self.show("list")
            self.status("↑↓ choose · Enter check%s" % offline, WARN if down else MUTE)
        else:
            self.show("none")
            self.status("No games found. Check the spelling.%s" % offline, WARN)

    def on_input_submitted(self, event):
        if event.input.id != "q":
            return
        lst = self.screen_stack[0].query_one("#list", OptionList)
        if self.results and not lst.has_class("hidden"):
            self.pick(lst.highlighted or 0)

    def on_option_list_option_selected(self, event):
        self.pick(int(event.option.id))

    # -------------------------------------------------------------- check
    def pick(self, i):
        g = self.results[i]
        q = self.screen_stack[0].query_one("#q", Input)
        self.picked = g["name"]
        q.value = g["name"]
        q.focus()
        q.action_select_all()  # typing replaces it
        self.show("none")
        self.status("Checking %s…" % g["name"])
        self.check(g)

    @work(thread=True, exclusive=True, group="check")
    def check(self, g):
        try:
            game = game_details(g)
        except Exception:  # never leave the user without an answer
            game = dict(g, failed=["the game sites"], notes=[], reqs={})
        self.call_from_thread(self.checked, g, game)

    def checked(self, g, game):
        if self.picked != g["name"]:
            return
        self.game = game
        self.answer()

    def answer(self):
        if self.specs is None:
            self.status("Reading your PC specs…")
            return
        game = self.game
        r = self.result = estimate(config.apply(self.specs, self.fixes), game, self.goal)
        root = self.screen_stack[0]
        color = VERDICTS[r["verdict"]][2]
        name = Text(game["name"])
        if game.get("year"):
            name.append("  %s" % game["year"], MUTE)
        root.query_one("#gname", Static).update(name)
        banner = root.query_one("#banner", Banner)
        banner.verdict = r["verdict"]
        banner.refresh(layout=True)
        root.query_one("#reason", Static).update(Text(r["reason"], justify="center"))

        level = r["presets"].index(r["preset"]) + 1
        res = ["1080p", "2K", "4K"].index(r["res"]) + 1
        fps = {"<30 fps": 0, ">30 fps": 1, ">60 fps": 2, ">120 fps": 3}[r["fps_bucket"]]
        for wid, value, n, total in (("preset", r["preset"].upper(), level, 4), ("res", r["res"], res, 3),
                                     ("fps", "~%d fps" % r["fps"], fps, 3)):
            t = Text(value, style="bold", justify="center")
            t.append("\n")
            t.append_text(meter(n, total, color))
            root.query_one("#" + wid, Static).update(t)
        root.query_one("#card").set_class(r["verdict"] != "run", "dim")

        modes = Text(justify="center")
        for mode, o in r["options"].items():
            on = mode == r["goal"]
            modes.append("%s %s %d fps: " % ("●" if on else "○", mode.title(), o["target"]),
                         "bold" if on else MUTE)
            modes.append("%s %s ~%d\n" % (o["preset"], o["res"], o["fps"]),
                         (color if on else MUTE) if o["reached"] else WARN)
        modes.append("F5 switches", MUTE)
        root.query_one("#modes", Static).update(modes)

        notes = Text()
        if r["verdict"] != "run":
            notes.append("Settings above are what your PC could do if the game worked.\n", MUTE)
        for w in r["why"]:
            notes.append("• ", color)
            notes.append(w + "\n")
        notes.append("Guess confidence: %s" % r["confidence"],
                     {"High": OK, "Medium": WARN, "Low": BAD}[r["confidence"]])
        root.query_one("#why", Static).update(notes)
        root.query_one("#details", Static).update(self.details(game, r))
        self.show("card")
        root.query_one("#card", VerticalScroll).scroll_home(animate=False)
        self.status("Type to search again · F3 details")

    def details(self, game, r):
        grid = Table(title="Guessed fps", title_style=MUTE, expand=True, border_style="#2a3f78")
        grid.add_column("")
        for p in r["presets"]:
            grid.add_column(p, justify="right")
        for row in r["grid"]:
            grid.add_row(row[0], *[Text(str(f), OK if f >= 60 else WARN if f >= 30 else BAD) for f in row[1:]])
        facts = Table.grid(padding=(0, 2))
        facts.add_column(style=MUTE, no_wrap=True)
        facts.add_column(overflow="fold")
        pdb, ac = game.get("protondb") or {}, game.get("anticheat")
        for a, b in (
            ("ProtonDB", "%s (%s reports)" % (pdb.get("trending") or pdb.get("tier"), pdb.get("reports"))
             if pdb else "no data"),
            ("Steam Deck", game.get("deck") or "no data"),
            ("Anti-cheat", "%s · %s" % (", ".join(ac["anticheats"]) or "yes", ac["status"]) if ac else "none known"),
            ("Runs via", r["layer"]),
            ("GPU score", "yours %s (%s) · game wants %s" % (r["your_gpu_score"], r["your_gpu"], r["need_gpu_score"])),
        ):
            facts.add_row(a, Text(str(b)))
        parts = [grid, facts]
        for label, n in (("Anti-cheat notes", (ac or {}).get("notes") or []),):
            if n:
                parts += [Text("\n" + label, "bold"), Text("\n".join(n), MUTE)]
        for level in ("minimum", "recommended"):
            req = (game.get("reqs") or {}).get(level)
            if req and req.get("text"):
                parts += [Text("\n" + level.title(), "bold"), Text(req["text"], MUTE)]
        return Group(*parts)

    # -------------------------------------------------------------- keys
    def check_action(self, action, parameters):
        if action == "move" and isinstance(self.screen, SpecsScreen):
            return False
        return True

    def action_move(self, step):
        root = self.screen_stack[0]
        lst = root.query_one("#list", OptionList)
        if not lst.has_class("hidden"):
            lst.action_cursor_down() if step > 0 else lst.action_cursor_up()
        else:
            root.query_one("#card", VerticalScroll).scroll_relative(y=3 * step, animate=False)

    def action_page(self, step):
        card = self.screen_stack[0].query_one("#card", VerticalScroll)
        card.scroll_relative(y=step * max(3, card.size.height - 2), animate=False)

    def action_back(self):
        q = self.screen_stack[0].query_one("#q", Input)
        self.picked = ""
        q.value = ""
        q.focus()

    def action_specs(self):
        if not isinstance(self.screen, SpecsScreen):
            self.push_screen(SpecsScreen(), lambda _: self.game and self.answer())

    def action_goal(self):
        self.goal = "quality" if self.goal == "performance" else "performance"
        config.save_goal(self.goal)
        if self.game:
            self.answer()
        else:
            self.notify("Mode: %s" % self.goal.title())

    def action_details(self):
        if self.game and self.result:
            d = self.screen_stack[0].query_one("#details")
            d.toggle_class("hidden")
            if not d.has_class("hidden"):
                self.call_after_refresh(d.scroll_visible, top=True)

    def action_open(self):
        sid = (self.game or {}).get("steam")
        if sid:
            webbrowser.open("https://www.protondb.com/app/" + sid)
        else:
            self.notify("No ProtonDB page for this game.")
