"""Game data: Steam, GOG, PCGamingWiki, ProtonDB, AreWeAntiCheatYet. Cached on disk for offline use."""
import gzip
import hashlib
import html
import json
import os
import re
import tempfile
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import __version__
from .hardware import find_cpus, find_gpus

UA = "Mozilla/5.0 (X11; Linux x86_64) ProtonRun/" + __version__
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "protonrun")
PCGW = "https://www.pcgamingwiki.com/w/api.php?format=json&"
HOUR = 3600


class NotFound(Exception):
    pass


def http_json(url, ttl=6 * HOUR, timeout=10):
    """Fetch JSON. Fresh cache wins; if the network fails, an old copy is better than nothing."""
    path = os.path.join(CACHE_DIR, hashlib.sha1(url.encode()).hexdigest() + ".json")
    cached = None
    try:
        with open(path) as f:
            cached = json.load(f)
        if time.time() - os.path.getmtime(path) < ttl:
            return cached
    except (OSError, ValueError):
        pass
    error = None
    for attempt in (1, 2):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/json, */*", "Accept-Encoding": "gzip",
                "Accept-Language": "en-US,en"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            val = json.loads(raw.decode("utf-8", "replace"))
            _store(path, val)
            return val
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound(url)
            error = e
            break  # rate limit or server error: hammering it again will not help
        except Exception as e:
            error = e
            if attempt == 1:
                time.sleep(0.5)
    if cached is not None:
        return cached
    raise error


def _store(path, val):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=CACHE_DIR, suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(val, f)
        os.replace(tmp, path)
    except OSError:
        pass  # a read-only home must not break the app


def safe(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception:
        return None


# ------------------------------------------------------------------ names
def title_key(s):
    """Same game spelled slightly differently. Keeps words like Remastered/Enhanced."""
    s = html.unescape(s or "").lower()
    s = re.sub(r"[®™©]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\bthe\b", " ", s).strip()


def base_key(s):
    """Looser: also drops edition words, for matching the anti-cheat list."""
    s = re.sub(r"\b(edition|game of year|goty|definitive|enhanced|remastered|complete|legacy)\b", " ", title_key(s))
    return " ".join(s.replace(" of year ", " ").split())


ABBREVIATIONS = {
    "gta": "grand theft auto", "cod": "call of duty", "lol": "league of legends", "r6": "rainbow six siege",
    "cs2": "counter strike 2", "csgo": "counter strike", "rdr2": "red dead redemption 2",
    "rdr": "red dead redemption", "bg3": "baldur's gate 3", "gow": "god of war", "nfs": "need for speed",
    "tlou": "the last of us", "bf": "battlefield", "pubg": "pubg battlegrounds",
}


def expand_query(q):
    return " ".join(ABBREVIATIONS.get(w, w) for w in q.lower().split())


JUNK = re.compile(r"\b(soundtrack|artbook|art book|sfx|wallpapers?|season pass|bonus content|dlc|demo|redmod|redkit)\b"
                  r"|\s[-–—:]\s.*\b(pack|bundle|collection)\b", re.I)


# ------------------------------------------------------------------ search
def search_steam(q):
    u = "https://store.steampowered.com/api/storesearch/?l=english&cc=US&term=" + urllib.parse.quote(q)
    return [{"name": it.get("name"), "steam": str(it.get("id")), "stores": ["Steam"],
             "linux": bool((it.get("platforms") or {}).get("linux"))}
            for it in http_json(u).get("items") or [] if it.get("type") == "app"]


def search_gog(q):
    u = ("https://catalog.gog.com/v1/catalog?limit=10&order=desc%3Ascore&productType=in%3Agame&query=like%3A"
         + urllib.parse.quote(q))
    out = []
    for p in http_json(u).get("products") or []:
        year = str(p.get("releaseDate") or "")[:4]
        out.append({"name": p.get("title"), "gog": str(p.get("id")), "stores": ["GOG"],
                    "linux": "linux" in (p.get("operatingSystems") or []),
                    "year": int(year) if year.isdigit() else None})
    return out


def search_pcgw(q):
    """PCGamingWiki covers games outside Steam/GOG (Valorant, Fortnite, Minecraft, ...)."""
    u = PCGW + "action=query&list=search&srlimit=20&srsearch=" + urllib.parse.quote(q)
    words = title_key(q).split()
    out = []
    for row in (http_json(u).get("query") or {}).get("search") or []:
        title = row.get("title") or ""
        key = title_key(title)
        if all(w in key for w in words) and not str(row.get("snippet", "")).startswith("#REDIRECT"):
            out.append({"name": title, "pcgw": title, "stores": []})
    return out


def merge(lists, q):
    res = {}
    for src in ("steam", "gog", "pcgw"):
        for g in lists.get(src) or []:
            name = g.get("name")
            if not name or (JUNK.search(name) and not JUNK.search(q)):
                continue
            k = title_key(name)
            cur = res.get(k)
            if cur is None:
                res[k] = dict(g, order=len(res))
                continue
            for f in ("steam", "gog", "pcgw", "year"):
                if not cur.get(f) and g.get(f):
                    cur[f] = g[f]
            cur["linux"] = cur.get("linux") or g.get("linux")
            cur["stores"] = list(dict.fromkeys(cur["stores"] + g["stores"]))
    ql = title_key(q)

    def rank(g):
        k = title_key(g["name"])
        return (k != ql, not k.startswith(ql), g["order"])
    return sorted(res.values(), key=rank)[:15]


def search_all(q):
    """-> (results, names of the sites that could not be reached)"""
    q = expand_query((q or "").strip())
    if len(q) < 2:
        return [], []
    lists, down = {}, []
    sites = (("steam", "Steam", search_steam), ("gog", "GOG", search_gog), ("pcgw", "PCGamingWiki", search_pcgw))
    with ThreadPoolExecutor(3) as pool:
        jobs = [(k, label, pool.submit(fn, q)) for k, label, fn in sites]
        for k, label, job in jobs:
            try:
                lists[k] = job.result()
            except Exception:
                down.append(label)
    return merge(lists, q), down


# ------------------------------------------------------------------ requirements
def strip_tags(h):
    h = re.sub(r"<br\s*/?>|</li>|</p>", "\n", h or "", flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", h))


def parse_reqs(text):
    """Plain text of one requirement block -> {gpu, cpu, ram, ...}."""
    t = text or ""
    r = {"text": "\n".join(x.strip() for x in re.sub(r"[ \t]+", " ", t).splitlines() if x.strip())[:900]}
    gl = re.search(r"(graphics|video card|video|gpu)\s*:?(.+)", t, re.I)
    g = find_gpus(gl.group(2) if gl else t) or find_gpus(t)
    if g:
        r["gpu_options"] = g
        r["gpu"] = min(x[1] for x in g)
    cl = re.search(r"(processor|cpu)\s*:?(.+)", t, re.I)
    c = find_cpus(cl.group(2) if cl else t)
    if c:
        r["cpu_options"] = c
        r["cpu"] = min(x[1] for x in c)
    m = (re.search(r"(?:memory|ram)\s*:?\s*(\d+(?:\.\d+)?)\s*(gb|mb)", t, re.I)
         or re.search(r"(\d+(?:\.\d+)?)\s*(gb|mb)\s*(?:of\s*)?(?:system\s*)?ram", t, re.I))
    if m:
        r["ram"] = float(m.group(1)) / (1024 if m.group(2).lower() == "mb" else 1)
    # disk size and tiny video memory tell small games apart when no GPU is named
    m = (re.search(r"(?:storage|hard (?:drive|disk)[\w ]*?)\s*:?\s*(\d+(?:\.\d+)?)\s*(gb|mb)", t, re.I)
         or re.search(r"(\d+(?:\.\d+)?)\s*(gb|mb)\s*(?:of )?(?:available|free)", t, re.I))
    if m:
        r["storage"] = float(m.group(1)) / (1024 if m.group(2).lower() == "mb" else 1)
    m = re.search(r"(\d+)\s*mb\s*(?:of )?(?:video|vram|graphics)", t, re.I)
    if m:
        r["vram_mb"] = int(m.group(1))
    return r


def clean_wiki(s):
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->|\{\{[^{}]*\}\}", " ", s or "", flags=re.S)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return " ".join(strip_tags(s).split())


def parse_wikitext(w):
    """PCGamingWiki page source -> appid, year, native Linux, Windows requirements."""
    info = {}
    m = re.search(r"\|\s*steam appid\s*=[ \t]*(\d+)", w)
    if m:
        info["steam"] = m.group(1)
    dates = dict(re.findall(r"\{\{Infobox game/row/date\|([^|}]+)\|([^|}<]*)", w))
    years = re.findall(r"(?:19|20)\d\d", dates.get("Windows") or " ".join(dates.values()))
    if years:
        info["year"] = int(years[0])
    info["linux_native"] = bool(re.search(r"(?:19|20)\d\d", dates.get("Linux", "")))
    for block in re.split(r"\{\{System requirements", w)[1:]:
        f = dict((k, clean_wiki(v)) for k, v in
                 re.findall(r"^\|\s*(\w+)\s*=[ \t]*(.*)$", block.split("\n}}")[0], re.M))
        if f.get("OSfamily", "").lower() != "windows":
            continue
        reqs = {}
        for level, pre in (("minimum", "min"), ("recommended", "rec")):
            rows = [("Processor", f.get(pre + "CPU")), ("Memory", f.get(pre + "RAM")),
                    ("Graphics", f.get(pre + "GPU"))]
            text = "\n".join("%s: %s" % (a, b) for a, b in rows if b)
            if text:
                reqs[level] = parse_reqs(text)
        info["reqs"] = reqs
        break
    return info


def pcgw_page(title):
    u = (PCGW + "action=query&prop=revisions&rvprop=content&rvslots=main&redirects=1&titles="
         + urllib.parse.quote(title))
    for page in ((http_json(u, ttl=24 * HOUR).get("query") or {}).get("pages") or {}).values():
        for rev in page.get("revisions") or []:
            return parse_wikitext(((rev.get("slots") or {}).get("main") or {}).get("*") or "")
    return None


# ------------------------------------------------------------------ anti-cheat
# Used only when AreWeAntiCheatYet has no entry or cannot be reached.
BLOCKED = {"valorant", "league of legends", "apex legends", "destiny 2", "rainbow six siege",
           "call of duty warzone", "call of duty black ops 6", "call of duty black ops 7",
           "pubg battlegrounds", "ea sports fc", "battlefield 2042", "battlefield 6"}


def anticheat_for(steam_id, name):
    data = safe(http_json, "https://raw.githubusercontent.com/AreWeAntiCheatYet/AreWeAntiCheatYet/master/games.json",
                24 * HOUR, 20) or []
    g = None
    if steam_id:
        g = next((x for x in data if str((x.get("storeIds") or {}).get("steam")) == str(steam_id)), None)
    if not g:
        key = base_key(name)
        g = next((x for x in data if base_key(x.get("name")) == key), None)
    if g:
        notes = [n[0] for n in g.get("notes") or [] if isinstance(n, list) and n and isinstance(n[0], str)]
        return {"status": g.get("status"), "anticheats": g.get("anticheats") or [], "notes": notes,
                "source": "AreWeAntiCheatYet"}
    key = base_key(name)
    if any(re.match(re.escape(b) + r"( \d+| \d\d)?$", key) for b in BLOCKED):
        return {"status": "Denied", "anticheats": [], "notes": [], "source": "built-in list"}
    return None


# ------------------------------------------------------------------ one game
def steam_details(info, reqs, steam_id):
    d = http_json("https://store.steampowered.com/api/appdetails?l=english&cc=US&appids=" + steam_id)
    d = (d or {}).get(steam_id) or {}
    if not d.get("success"):
        return
    dd = d["data"]
    base = (dd.get("fullgame") or {}).get("appid")
    if dd.get("type") in ("dlc", "demo", "music") and base and str(base) != steam_id:
        info["notes"].append("That entry is an add-on; showing the base game.")
        info["steam"] = str(base)
        return steam_details(info, reqs, str(base))
    info["name"] = dd.get("name") or info["name"]
    info["linux_native"] = info.get("linux_native") or bool((dd.get("platforms") or {}).get("linux"))
    m = re.search(r"(19|20)\d\d", (dd.get("release_date") or {}).get("date") or "")
    if m:
        info["year"] = int(m.group(0))
    pr = dd.get("pc_requirements")
    if isinstance(pr, dict):
        for k in ("minimum", "recommended"):
            if pr.get(k):
                reqs[k] = parse_reqs(strip_tags(pr[k]))
    cats = [c.get("description", "") for c in dd.get("categories") or []]
    info["single_player"] = "Single-player" in cats
    info["got_store_data"] = True


def gog_details(info, reqs, gog_id):
    d = http_json("https://api.gog.com/v2/games/%s?locale=en-US" % gog_id)
    info["got_store_data"] = True
    for osd in (d.get("_embedded") or {}).get("supportedOperatingSystems") or []:
        osn = ((osd.get("operatingSystem") or {}).get("name") or "").lower()
        if osn == "linux":
            info["linux_native"] = True
        if osn != "windows" or reqs:
            continue
        for sr in osd.get("systemRequirements") or []:
            typ = (sr.get("type") or "").lower()
            txt = "\n".join("%s %s" % (x.get("name", ""), x.get("description", ""))
                            for x in sr.get("requirements") or [])
            if typ in ("minimum", "recommended") and txt.strip():
                reqs[typ] = parse_reqs(txt)


def game_details(game):
    """game = one search result. Always returns something the engine can guess from."""
    info = {"name": game.get("name") or "", "steam": game.get("steam"), "gog": game.get("gog"),
            "year": game.get("year"), "linux_native": bool(game.get("linux")), "notes": [], "failed": []}
    reqs = {}

    def step(label, fn, *a):
        try:
            return fn(*a)
        except NotFound:
            return None
        except Exception:
            info["failed"].append(label)
            return None

    wiki = None
    if game.get("pcgw") and not info["steam"]:
        wiki = step("PCGamingWiki", pcgw_page, game["pcgw"])
        if wiki and wiki.get("steam"):
            info["steam"] = wiki["steam"]
    if info["steam"]:
        step("Steam", steam_details, info, reqs, info["steam"])
    if info["gog"] and not reqs:
        step("GOG", gog_details, info, reqs, info["gog"])
    if not reqs:
        wiki = wiki or step("PCGamingWiki", pcgw_page, game.get("pcgw") or info["name"])
    if wiki:
        reqs = reqs or wiki.get("reqs") or {}
        info["year"] = info["year"] or wiki.get("year")
        info["linux_native"] = info["linux_native"] or wiki.get("linux_native", False)
        info["got_store_data"] = True
    sid = info["steam"]
    if sid:
        pdb = step("ProtonDB", http_json, "https://www.protondb.com/api/v1/reports/summaries/%s.json" % sid)
        if pdb and pdb.get("tier"):
            info["protondb"] = {"tier": pdb.get("tier"), "trending": pdb.get("trendingTier"),
                                "reports": pdb.get("total")}
        deck = step("Steam Deck report", http_json,
                    "https://store.steampowered.com/saleaction/ajaxgetdeckappcompatibilityreport?nAppID=" + sid)
        res = (deck or {}).get("results")
        if isinstance(res, dict):
            info["deck"] = {1: "Unsupported", 2: "Playable", 3: "Verified"}.get(res.get("resolved_category"))
    info["reqs"] = reqs
    info["anticheat"] = safe(anticheat_for, sid, info["name"])
    return info
