"""Rough GPU and CPU speed tables, and parsers for the names found on PCs and store pages."""
import html
import re

# ---------------------------------------------------------------- GPU table
# Rough relative gaming speed. RTX 3060 desktop = 100. Rough on purpose.
GPUS = {
    # NVIDIA RTX 50/40/30/20
    "rtx 5090": 400, "rtx 5080": 295, "rtx 5070 ti": 260, "rtx 5070": 215, "rtx 5060 ti": 165,
    "rtx 5060": 145, "rtx 5050": 112,
    "rtx 4090": 360, "rtx 4080 super": 282, "rtx 4080": 275, "rtx 4070 ti super": 238,
    "rtx 4070 ti": 220, "rtx 4070 super": 205, "rtx 4070": 175, "rtx 4060 ti": 140, "rtx 4060": 117,
    "rtx 3090 ti": 215, "rtx 3090": 200, "rtx 3080 ti": 195, "rtx 3080": 175, "rtx 3070 ti": 145,
    "rtx 3070": 137, "rtx 3060 ti": 120, "rtx 3060": 100, "rtx 3050": 72, "rtx 2080 ti": 150,
    "rtx 2080 super": 128, "rtx 2080": 120, "rtx 2070 super": 112, "rtx 2070": 100,
    "rtx 2060 super": 95, "rtx 2060": 80, "titan rtx": 155,
    # NVIDIA GTX
    "gtx 1660 ti": 73, "gtx 1660 super": 72, "gtx 1660": 63, "gtx 1650 super": 60, "gtx 1650": 48,
    "gtx 1630": 30, "gtx 1080 ti": 122, "gtx 1080": 95, "gtx 1070 ti": 88, "gtx 1070": 78,
    "gtx 1060 3 gb": 54, "gtx 1060": 60, "gtx 1050 ti": 37, "gtx 1050": 30, "gt 1030": 15,
    "gtx 980 ti": 78, "gtx 980": 62, "gtx 970": 52, "gtx 960": 37, "gtx 950": 32,
    "gtx 750 ti": 22, "gtx 750": 18, "gtx 780 ti": 55, "gtx 780": 45, "gtx 770": 37, "gtx 760": 30,
    "gtx 680": 35, "gtx 670": 32, "gtx 660 ti": 29, "gtx 660": 25, "gtx 650 ti": 18, "gtx 650": 13,
    "gtx 580": 22, "gtx 570": 19, "gtx 560 ti": 16, "gtx 560": 14, "gtx 480": 18, "gtx 470": 15,
    "gtx 460": 12, "gts 450": 8, "gtx 285": 8, "gtx 280": 7, "gtx 260": 6, "gts 250": 5,
    "9800 gt": 4, "8800 gt": 4, "titan x": 80, "titan xp": 125, "titan v": 150,
    "mx 550": 22, "mx 450": 18, "mx 350": 12, "mx 250": 11, "mx 150": 10, "mx 130": 7,
    # AMD
    "rx 9070 xt": 245, "rx 9070": 215, "rx 9060 xt": 150, "rx 9060": 130,
    "rx 7900 xtx": 285, "rx 7900 xt": 245, "rx 7900 gre": 210, "rx 7800 xt": 190, "rx 7700 xt": 160,
    "rx 7700": 150, "rx 7600 xt": 115, "rx 7600": 110, "rx 6950 xt": 215, "rx 6900 xt": 200,
    "rx 6800 xt": 190, "rx 6800": 165, "rx 6750 xt": 140, "rx 6750 gre": 130, "rx 6700 xt": 133,
    "rx 6700": 120, "rx 6650 xt": 112, "rx 6600 xt": 108, "rx 6600": 95, "rx 6500 xt": 55,
    "rx 6400": 42, "rx 5700 xt": 105, "rx 5700": 95, "rx 5600 xt": 87, "rx 5600": 80,
    "rx 5500 xt": 60, "rx 5500": 55, "radeon vii": 100, "vega 64": 80, "vega 56": 72,
    "rx 590": 62, "rx 580": 58, "rx 570": 48, "rx 480": 55, "rx 470": 45, "rx 560": 28,
    "rx 550": 15, "rx 460": 26, "r9 fury x": 65, "r9 fury": 60, "r9 nano": 58, "r9 390x": 55,
    "r9 390": 50, "r9 380x": 40, "r9 380": 38, "r9 290x": 48, "r9 290": 45, "r9 285": 34,
    "r9 280x": 38, "r9 280": 33, "r9 270x": 30, "r9 270": 27, "r7 370": 25, "r7 360": 18,
    "r7 265": 22, "r7 260x": 17, "r7 250": 9, "hd 7970": 35, "hd 7950": 30, "hd 7870": 24,
    "hd 7850": 20, "hd 7790": 17, "hd 7770": 13, "hd 6970": 17, "hd 6950": 15, "hd 6870": 13,
    "hd 6850": 11, "hd 5870": 13, "hd 5850": 11, "hd 4870": 6, "hd 4850": 5,
    # Integrated / handheld
    "890 m": 50, "880 m": 45, "8060 s": 160, "8050 s": 120, "780 m": 40, "760 m": 33,
    "740 m": 22, "680 m": 33, "660 m": 22, "610 m": 9, "vega 11": 18, "vega 10": 16, "vega 8": 15,
    "vega 7": 15, "vega 6": 12, "vega 3": 7, "vangogh": 25, "van gogh": 25, "custom gpu 0405": 25,
    "custom gpu 0932": 27, "steam deck": 25,
    "arc b 580": 125, "arc b 570": 110, "arc a 770": 110, "arc a 750": 100, "arc a 580": 88,
    "arc a 380": 45, "arc a 310": 25, "arc 140 v": 42, "arc 130 v": 36, "arc 140 t": 38,
    "iris xe": 15, "iris plus": 9, "uhd 770": 8, "uhd 750": 7, "uhd 730": 6, "uhd 630": 6,
    "uhd 620": 4.5, "uhd 600": 2.5, "hd 630": 6, "hd 620": 4.5, "hd 530": 5, "hd 520": 4,
    "hd 4600": 4, "hd 4400": 3, "hd 4000": 2, "hd 3000": 1,
}
# names used by the PC (vulkaninfo / lspci) that differ from shop names
GPU_ALIASES = [(r"\bintel arc\b", "arc 140 t"), (r"\bradeon\s*(\(|$)", "vega 8")]


def norm(s):
    """Lowercase and split letters from digits so spellings compare equal."""
    s = html.unescape(s or "").lower()
    s = re.sub(r"[®™©]|\(r\)|\(tm\)", " ", s)
    s = s.replace("-", " ").replace("_", " ")
    s = re.sub(r"([a-z])(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([a-z])", r"\1 \2", s)
    s = re.sub(r"\b(graphics|geforce|corporation)\b", " ", s)
    s = re.sub(r"\s+", " ", s)
    return " " + s.strip() + " "


_GPU_KEYS = sorted(((norm(k).strip(), v, k) for k, v in GPUS.items()), key=lambda x: -len(x[0]))
_MOBILE_OK = ("rtx", "gtx", "rx", "radeon vii")


def find_gpus(text):
    """Return list of (name, score) for every GPU mentioned in text."""
    t = norm(text)
    used = [False] * len(t)
    out = []
    for nk, score, key in _GPU_KEYS:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(nk) + r"(?![a-z0-9])", t):
            a, b = m.span()
            if any(used[a:b]):
                continue
            for i in range(a, b):
                used[i] = True
            sc = float(score)
            after = t[b:b + 14]
            if key.startswith(_MOBILE_OK) and (re.match(r"\s?m\b", after) or re.search(r"laptop|mobile|max q", t)):
                sc *= 0.75  # laptop chip
            out.append((key, sc, a))
    out.sort(key=lambda x: x[2])
    return [(k, s) for k, s, _ in out]


# APU / iGPU code names that drivers report instead of a shop name
APU_CODENAMES = [(r"strix halo", "8060 s"), (r"strix|krackan", "890 m"), (r"phoenix|hawk ?point", "780 m"),
                 (r"rembrandt|yellow carp", "680 m"), (r"cezanne|renoir|lucienne|barcelo|green sardine", "vega 8"),
                 (r"raphael|granite ridge|mendocino", "610 m"), (r"van ?gogh|sephiroth", "vangogh"),
                 (r"picasso|raven ridge", "vega 8")]


def gpu_score(name, ambiguous=False):
    """Best (key, score) in a GPU name. ambiguous=True for lspci names that list
    several cards sharing one chip ("RX 6800/6800 XT / 6900 XT"): take the lowest."""
    g = find_gpus(name)
    if g:
        return (min if ambiguous else max)(g, key=lambda x: x[1])
    text = (name or "").lower()
    for pat, key in APU_CODENAMES:
        if re.search(pat, text):
            return (key, float(GPUS[key]))
    low = norm(name).strip()
    for pat, v in GPU_ALIASES:
        if re.search(pat, low):
            return (v, float(GPUS[v]))
    return None


# ---------------------------------------------------------------- CPU score
# Ryzen 5 3600 = 100 (gaming speed, rough)
INTEL_GEN = {1: 33, 2: 45, 3: 50, 4: 55, 5: 58, 6: 65, 7: 70, 8: 85, 9: 90, 10: 95, 11: 105,
             12: 135, 13: 150, 14: 155}
INTEL_TIER = {"3": 0.75, "5": 1.0, "7": 1.12, "9": 1.2}
RYZEN_GEN = {1: 55, 2: 62, 3: 100, 4: 85, 5: 130, 6: 115, 7: 150, 8: 140, 9: 170}
RYZEN_TIER = {"3": 0.75, "5": 1.0, "7": 1.1, "9": 1.15}


def find_cpus(text):
    t = html.unescape(text or "").lower().replace("®", " ").replace("™", " ")
    t = re.sub(r"\(r\)|\(tm\)", " ", t)
    out = []
    for m in re.finditer(r"\bi([3579])[\s\-]*(\d{3,5})([a-z]{0,2}\d?)\b", t):
        tier, num, suf = m.group(1), m.group(2), m.group(3)
        if len(num) == 3:
            gen = 1
        elif len(num) == 4 and num[0] == "1":  # mobile 10th-14th gen, e.g. 1165G7, 1235U
            gen = int(num[:2])
        else:
            gen = int(num[:-3])
        base = INTEL_GEN.get(gen, 155 if gen > 14 else 33)
        sc = base * INTEL_TIER[tier]
        if suf.startswith(("u", "g")): sc *= 0.6
        elif suf.startswith("p"): sc *= 0.75
        elif suf.startswith("y"): sc *= 0.4
        elif suf in ("h", "hq", "hk", "hs"): sc *= 0.85
        out.append(("Core i%s-%s%s" % (tier, num, suf.upper()), sc))
    for m in re.finditer(r"\bultra\s?([579])\s?(\d{3})([a-z]{0,2})\b", t):
        tier, num, suf = m.group(1), m.group(2), m.group(3)
        base = 150 if num[0] == "2" and suf in ("k", "", "f", "kf", "hx") else (95 if suf == "v" else 105)
        out.append(("Core Ultra %s %s" % (tier, num), base * {"5": 1, "7": 1.1, "9": 1.15}[tier]))
    for m in re.finditer(r"\bryzen\s?(?:ai\s?)?([3579])\s?(?:pro\s?)?(?:hx\s?)?(\d{3,4})\s?([a-z0-9]{0,4})\b", t):
        tier, num, suf = m.group(1), m.group(2), m.group(3)
        if len(num) == 3:  # Ryzen AI 9 HX 370 style
            sc = 140 * RYZEN_TIER[tier]
        else:
            sc = RYZEN_GEN.get(int(num[0]), 100) * RYZEN_TIER[tier]
            if "x3d" in suf: sc *= 1.2
            elif suf.startswith("u"): sc *= 0.7
            elif suf.startswith("h"): sc *= 0.85
        out.append(("Ryzen %s %s%s" % (tier, num, suf.upper()), sc))
    for pat, sc, nm in ((r"\bthreadripper\b", 130, "Threadripper"), (r"\bfx[\s\-]?(9\d{3}|8\d{3})", 45, "FX-8xxx"),
                        (r"\bfx[\s\-]?6\d{3}", 38, "FX-6xxx"), (r"\bfx[\s\-]?4\d{3}", 30, "FX-4xxx"),
                        (r"\bphenom\s?ii", 25, "Phenom II"), (r"\bcore\s?2\s?quad|\bq\d{4}\b", 22, "Core 2 Quad"),
                        (r"\bcore\s?2\s?duo|\be[678]\d{3}\b", 15, "Core 2 Duo"), (r"custom apu 0405|custom apu 0932|steam deck", 70, "Steam Deck APU"),
                        (r"\bpentium\b", 28, "Pentium"), (r"\bceleron\b", 18, "Celeron"),
                        (r"\bathlon\b", 25, "Athlon"), (r"\ba(?:8|10)[\s\-]\d{4}", 22, "AMD A-series")):
        if re.search(pat, t):
            out.append((nm, sc))
    return out


def cpu_score(name, threads=None):
    c = find_cpus(name)
    if c:
        return max(c, key=lambda x: x[1])
    if "xeon" in (name or "").lower():
        return ("Xeon", 80.0)
    if threads:
        return ("unknown CPU (%d threads)" % threads, float(min(140, 20 + threads * 6)))
    return None


def is_integrated(key):
    return key.startswith(("uhd", "hd 6 3", "hd 620", "hd 630", "hd 530", "hd 520", "hd 4600", "hd 4400",
                           "hd 4000", "hd 3000", "iris", "vega 3", "vega 6", "vega 7", "vega 8", "vega 10",
                           "vega 11", "610 m", "660 m", "680 m", "740 m", "760 m", "780 m", "880 m", "890 m",
                           "8050 s", "8060 s", "vangogh", "van gogh", "custom gpu", "steam deck", "arc 1"))
