# ProtonRun

**Can my Linux PC run this game?** Search a game in your terminal and get:

- **RUN**, **WILL NOT RUN** or **BORKED**
- suggested settings: Low / Medium / High / Max
- resolution: 1080p / 2K / 4K
- estimated frame rate, for **Performance** (60 fps) or **Quality** (30 fps)

It reads your CPU, GPU, VRAM, RAM, screen, driver, distro, power state, Proton
installs and boot security by itself. The numbers are an **educated guess**, not
a benchmark: every answer says how confident it is.

## Install

```sh
git clone https://github.com/AlduwaihiRashed/protonrun
cd protonrun
./install.sh
protonrun
```

Or with [pipx](https://pipx.pypa.io) / [uv](https://docs.astral.sh/uv/):

```sh
pipx install git+https://github.com/AlduwaihiRashed/protonrun
uv tool install git+https://github.com/AlduwaihiRashed/protonrun
```

Needs Linux and Python 3.9+. Debian/Ubuntu also need `sudo apt install python3-venv`.
Uninstall with `./install.sh --uninstall`.

Optional tools that improve detection: `vulkan-tools` (vulkaninfo),
`mesa-utils` / `mesa-demos` (glxinfo), `pciutils` (lspci).

## Use

Type a game name, pick it with the arrows, press Enter.

| Key | Action |
| --- | --- |
| `F2` | Your specs; correct anything detected wrongly |
| `F3` | Details: fps table, requirements, ProtonDB, anti-cheat |
| `F4` | Open the game on ProtonDB |
| `F5` | Switch between Performance (60 fps) and Quality (30 fps) |
| `Esc` | New search |
| `Ctrl+Q` | Quit |

Without the interface:

```sh
protonrun --check "elden ring"
protonrun --check "elden ring" --goal quality
protonrun --specs
protonrun --selftest      # are the game sites answering?
```

## How it decides

1. **Does it work at all?** Native Linux build, anti-cheat status
   ([AreWeAntiCheatYet](https://areweanticheatyet.com)) and player reports
   ([ProtonDB](https://www.protondb.com)). Fortnite also checks Secure Boot, TPM,
   kernel lockdown, IOMMU and the BPF security module.
2. **Is your PC fast enough?** Popular games use tuned figures
   (`src/protonrun/games.py`). Other games compare your GPU/CPU with the requirements from
   Steam, GOG or [PCGamingWiki](https://www.pcgamingwiki.com). With no
   named GPU, it guesses from the download size and release year.

Game data is cached in `~/.cache/protonrun`, so games you have checked still work
offline. Nothing about your PC is sent anywhere; only your search text and the
chosen game reach the sites above.

## Wrong answer?

Press `F2` to check the detected specs first. When opening an issue, attach the
output of `protonrun --specs` and `protonrun --selftest`.

## Develop

```sh
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover tests
```

GPU and CPU speed scores live in `src/protonrun/hardware.py`; verdict and fps
rules in `src/protonrun/engine.py`. MIT licensed.
