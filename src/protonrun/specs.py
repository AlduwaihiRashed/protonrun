"""Read this PC's specs. Every probe is optional: a missing tool never breaks the scan."""
import glob
import os
import platform
import re
import shutil
import subprocess

from .hardware import gpu_score, is_integrated

HOME = os.path.expanduser("~")
STEAM_ROOTS = [HOME + p for p in (
    "/.steam/steam", "/.local/share/Steam", "/.steam/root", "/.steam/debian-installation",
    "/.var/app/com.valvesoftware.Steam/.local/share/Steam", "/.var/app/com.valvesoftware.Steam/data/Steam",
    "/snap/steam/common/.local/share/Steam")]
VENDORS = {"0x10de": "NVIDIA GPU", "0x1002": "AMD GPU", "0x8086": "Intel GPU"}


def run(cmd, timeout=6):
    try:
        exe = shutil.which(cmd[0])
        if not exe:
            return ""
        p = subprocess.run([exe] + cmd[1:], capture_output=True, text=True, timeout=timeout,
                           errors="replace", env=dict(os.environ, LC_ALL="C"))
        return p.stdout or ""
    except Exception:
        return ""


def readf(path):
    try:
        with open(path, errors="replace") as f:
            return f.read().strip()
    except Exception:
        return ""


def listdir(path):
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def nominal_gb(x):
    for s in (1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 32, 48, 64, 96, 128, 192, 256, 512):
        if s >= x * 0.98 and s - x < max(2.6, x * 0.2):
            return s
    return round(x)


def scan_cpu_ram(s):
    cpuinfo = readf("/proc/cpuinfo")
    m = re.search(r"model name\s*:\s*(.+)", cpuinfo)
    s["cpu"] = m.group(1).strip() if m else (platform.processor() or platform.machine() or "unknown")
    s["threads"] = os.cpu_count() or 0
    cores = set(re.findall(r"physical id\s*:\s*(\d+)[\s\S]*?core id\s*:\s*(\d+)", cpuinfo))
    s["cores"] = len(cores) or s["threads"]
    flags = re.search(r"^flags\s*:(.*)$", cpuinfo, re.M)
    s["avx512"] = "avx512f" in flags.group(1).split() if flags else None
    m = re.search(r"MemTotal:\s*(\d+)", readf("/proc/meminfo"))
    real = int(m.group(1)) / 1048576 if m else 0
    s["ram_gb"] = nominal_gb(real) if real else 0


def scan_gpu(s):
    found = []  # (name, ambiguous)
    driver, mesa, smi_vram = "", "", 0.0

    smi = run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
    for line in smi.splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) == 3 and re.match(r"[\d.]+$", p[1]):
            found.append((p[0], False))
            smi_vram = max(smi_vram, float(p[1]) / 1024)
            driver = "NVIDIA " + p[2]

    vk = run(["vulkaninfo", "--summary"], 10)
    for blk in re.split(r"\nGPU\d+:", vk)[1:]:
        dn = re.search(r"deviceName\s*=\s*(.+)", blk)
        di = re.search(r"driverInfo\s*=\s*(.+)", blk)
        if dn and "llvmpipe" not in dn.group(1).lower():
            found.append((dn.group(1).strip(), False))
            if di:
                driver = driver or di.group(1).strip()

    glx = run(["glxinfo", "-B"])
    m = re.search(r"OpenGL renderer string:\s*(.+)", glx)
    if m and "llvmpipe" not in m.group(1):
        found.append((m.group(1).strip(), False))
    m = re.search(r"Mesa\s+(\d+\.\d+(?:\.\d+)?)", glx + " " + driver)
    mesa = m.group(1) if m else ""

    for line in run(["lspci"]).splitlines():
        if re.search(r"VGA|3D controller|Display controller", line):
            found.append((line.split(": ", 1)[-1], True))

    if not driver:
        m = re.search(r"Kernel Module.*?(\d+\.\d+(?:\.\d+)?)", readf("/proc/driver/nvidia/version"))
        if m:
            driver = "NVIDIA " + m.group(1)

    best = None
    for name, ambiguous in found:
        sc = gpu_score(name, ambiguous)
        if sc and (best is None or sc[1] > best[2]):
            best = (name, sc[0], sc[1])
    if best:
        gpu = best[0]
    elif found:
        gpu = found[0][0]
    else:  # no tools at all: at least name the vendor
        ids = [readf("/sys/class/drm/%s/device/vendor" % c) for c in listdir("/sys/class/drm")
               if re.match(r"card\d+$", c)]
        gpu = next((VENDORS[v] for v in ("0x10de", "0x1002", "0x8086") if v in ids), "unknown")

    # Dedicated video memory only: shared system memory must not count as VRAM.
    vram = smi_vram
    if not vram:
        for p in glob.glob("/sys/class/drm/card*/device/mem_info_vram_total"):
            v = readf(p)
            if v.isdigit():
                vram = max(vram, int(v) / 1073741824)
        m = re.search(r"Dedicated video memory:\s*(\d+)\s*MB", glx)
        if m:
            vram = max(vram, int(m.group(1)) / 1024)
    if best and is_integrated(best[1]):
        vram = 0

    s["gpu"] = gpu
    s["gpu_all"] = list(dict.fromkeys(n for n, _ in found))
    s["vram_gb"] = round(vram, 1) if vram else None
    s["mesa"] = mesa or None
    s["gpu_driver"] = driver or ("Mesa " + mesa if mesa else "unknown")
    icd = []
    for d in ("/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d", "/usr/local/share/vulkan/icd.d",
              "/run/opengl-driver/share/vulkan/icd.d"):
        icd += [f for f in listdir(d) if f.endswith(".json") and "lvp" not in f]
    s["vulkan"] = bool(icd) or bool(vk and found)


def scan_screen(s):
    w = h = 0
    for status in glob.glob("/sys/class/drm/card*-*/status"):
        if readf(status) == "connected":
            m = re.match(r"(\d+)x(\d+)", readf(os.path.dirname(status) + "/modes"))
            if m and int(m.group(1)) > w:
                w, h = int(m.group(1)), int(m.group(2))
    if not w:
        for m in re.finditer(r"(\d{3,5})x(\d{3,5})[^\n]*\*", run(["xrandr", "--current"])):
            if int(m.group(1)) > w:
                w, h = int(m.group(1)), int(m.group(2))
    s["screen"] = "%dx%d" % (w, h) if w else None


def scan_power(s):
    s["laptop"], s["on_battery"] = False, False
    ps = "/sys/class/power_supply"
    for p in listdir(ps):
        base = os.path.join(ps, p)
        if readf(base + "/type") == "Battery" and readf(base + "/scope") != "Device":
            s["laptop"] = True
            if readf(base + "/status") == "Discharging":
                s["on_battery"] = True
    s["power_profile"] = run(["powerprofilesctl", "get"]).strip() or None


def scan_security(s):
    """What kernel-backed anti-cheat (Easy Anti-Cheat Linux v2) looks for. None = can't tell."""
    var = "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
    try:
        with open(var, "rb") as f:
            boot = f.read()[-1:] == b"\x01"
    except OSError:
        boot = None if os.path.isdir("/sys/firmware/efi") else False
    tpm = readf("/sys/class/tpm/tpm0/tpm_version_major")
    lockdown = readf("/sys/kernel/security/lockdown")
    lsm = readf("/sys/kernel/security/lsm")
    s["security"] = {
        "Secure Boot": boot,
        "TPM 2.0": tpm == "2",
        "Kernel lockdown (integrity)": ("[integrity]" in lockdown or "[confidentiality]" in lockdown) if lockdown else None,
        "IOMMU": bool(listdir("/sys/class/iommu")),
        "BPF security module": ("bpf" in lsm.split(",")) if lsm else None,
    }


def steam_libraries():
    libs = []
    for root in STEAM_ROOTS:
        if not os.path.isdir(root):
            continue
        libs.append(root)
        libs += re.findall(r'"path"\s+"([^"]+)"', readf(root + "/steamapps/libraryfolders.vdf"))
    return list(dict.fromkeys(os.path.realpath(p) for p in libs))


def scan_tools(s):
    libs = steam_libraries()
    proton = set()
    dirs = [os.path.join(r, sub) for r in libs for sub in ("steamapps/common", "compatibilitytools.d")]
    for d in dirs + ["/usr/share/steam/compatibilitytools.d"]:
        for f in listdir(d):
            if "proton" in f.lower() and not re.search(r"anticheat|battleye|voice", f, re.I):
                proton.add(f)
    s["proton"] = sorted(proton)
    flatpaks = run(["flatpak", "list", "--app", "--columns=application"])
    tools = []
    for name, bins, fid in (("Steam", ["steam"], "com.valvesoftware.Steam"),
                            ("Heroic", ["heroic"], "com.heroicgameslauncher.hgl"),
                            ("Lutris", ["lutris"], "net.lutris.Lutris"), ("Wine", ["wine"], None),
                            ("GameMode", ["gamemoderun"], None), ("MangoHud", ["mangohud"], None),
                            ("Gamescope", ["gamescope"], None),
                            ("ProtonUp-Qt", ["protonup-qt"], "net.davidotek.pupgui2"),
                            ("Bottles", ["bottles"], "com.usebottles.bottles")):
        if any(shutil.which(b) for b in bins) or (fid and fid in flatpaks) or (name == "Steam" and libs):
            tools.append(name)
    s["tools"] = tools


def scan_specs():
    s = {}
    osr = {}
    for line in (readf("/etc/os-release") or readf("/usr/lib/os-release")).splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            osr[k] = v.strip().strip('"')
    s["distro"] = osr.get("PRETTY_NAME") or platform.platform()
    s["kernel"] = platform.release()
    s["desktop"] = " / ".join(x for x in (os.environ.get("XDG_CURRENT_DESKTOP"),
                                          os.environ.get("XDG_SESSION_TYPE")) if x)
    for step in (scan_cpu_ram, scan_gpu, scan_screen, scan_power, scan_security, scan_tools):
        try:
            step(s)
        except Exception:
            pass  # a failed probe only leaves its own fields empty
    return s
