#!/bin/sh
# Installs ProtonRun for the current user. No root needed.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
dir=$data/protonrun
bin=$HOME/.local/bin
desktop=$data/applications/protonrun.desktop

if [ "${1:-}" = "--uninstall" ]; then
    rm -rf "$dir/venv" "$desktop" "$bin/protonrun"
    rmdir "$dir" 2>/dev/null || true
    echo "ProtonRun removed. Settings and cache: ~/.config/protonrun, ~/.cache/protonrun"
    exit 0
fi

command -v python3 >/dev/null || { echo "python3 is required." >&2; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9 or newer is required." >&2; exit 1; }

echo "Installing ProtonRun..."
mkdir -p "$dir" "$bin" "$data/applications"
rm -rf "$dir/venv"
if python3 -m venv "$dir/venv" 2>/dev/null; then
    "$dir/venv/bin/pip" install --quiet --disable-pip-version-check "$here"
elif command -v uv >/dev/null; then
    rm -rf "$dir/venv"
    uv venv --quiet "$dir/venv"
    uv pip install --quiet -p "$dir/venv" "$here"
else
    echo "Could not create a Python environment. On Debian/Ubuntu: sudo apt install python3-venv" >&2
    exit 1
fi
ln -sf "$dir/venv/bin/protonrun" "$bin/protonrun"
cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ProtonRun
Comment=Can my PC run this game?
Exec="$bin/protonrun"
Icon=applications-games
Terminal=true
Categories=Game;Utility;
EOF

echo "Done. Run: protonrun"
case ":$PATH:" in
    *":$bin:"*) ;;
    *) echo "Note: $bin is not in your PATH. Add it (fish: fish_add_path $bin) or run $bin/protonrun" ;;
esac
