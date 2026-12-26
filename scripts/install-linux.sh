#!/bin/sh
# Puts napkin into ~/.local for this user: the command, and Napkin Canvas with its icon among the desktop's programs.
#
#   scripts/install-linux.sh [-b BINARY]     builds it first, unless a BINARY is given
#   scripts/install-linux.sh -r              takes the three files away again; boards and ~/.napkin stay
#
# XDG_DATA_HOME stands for ~/.local/share and NAPKIN_BIN_DIR for ~/.local/bin. It does not use sudo.
set -eu

binary=""
remove=""
while getopts "b:rh" flag; do
	case "$flag" in
	b) binary=$OPTARG ;;
	r) remove=1 ;;
	h)
		sed -n '2,7s/^# \{0,1\}//p' "$0"
		exit 0
		;;
	*) exit 2 ;;
	esac
done

if [ "$(uname)" != Linux ]; then
	echo "error: this is for Linux; on a Mac use install.sh or scripts/build-app.sh" >&2
	exit 1
fi
case "$binary" in "" | /*) ;; *) binary=$PWD/$binary ;; esac
cd "$(dirname "$0")/.."

data=${XDG_DATA_HOME:-$HOME/.local/share}
program=${NAPKIN_BIN_DIR:-$HOME/.local/bin}/napkin
entry=$data/applications/napkin-canvas.desktop
icon=$data/icons/hicolor/scalable/apps/napkin-canvas.svg

# A cache of icons that is there would hide a new one; none is made where there was none.
tell_desktop() {
	icons=$data/icons/hicolor
	touch "$icons"
	if [ -e "$icons/icon-theme.cache" ] && command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -q -t -f "$icons" || true; fi
}

if [ -n "$remove" ]; then
	rm -f "$program" "$entry" "$icon"
	[ ! -d "$data/icons/hicolor" ] || tell_desktop
	echo "Removed $program and its entry"
	exit 0
fi

if [ -z "$binary" ]; then
	scripts/build.sh
	binary=$PWD/target/release/napkin
fi
version=$("$binary" --version)

mkdir -p "$(dirname "$program")" "$(dirname "$entry")" "$(dirname "$icon")"
# Moved into place: a napkin that runs keeps the file it was started from.
cp "$binary" "$program.new"
chmod 755 "$program.new"
mv "$program.new" "$program"
cp packaging/macos/icon.svg "$icon"
# Desktops do not all look into ~/.local/bin, so the entry has the whole path, quoted as its format wants it.
quoted=$(printf '%s' "$program" | sed 's/[\\"`$]/\\\\&/g; s/%/%%/g; s/[\\&|]/\\&/g')
sed "s|@NAPKIN@|\"$quoted\"|" packaging/linux/napkin-canvas.desktop >"$entry"
tell_desktop
echo "Installed $version: $program"
echo "It is in the launcher as Napkin Canvas, and \`napkin open\` starts it from a terminal."
