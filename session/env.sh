# every plasma session runs this
if [ -z "$PLASMAYOU_SESSION" ] && [ -x /usr/lib/plasmayou/swap-configs ]; then
    # the last one may have been ours, and ended in a reboot or a crash
    /usr/lib/plasmayou/swap-configs out
    if systemctl --user show-environment 2>/dev/null | grep -q '^PLASMAYOU_SESSION='; then
        systemctl --user unset-environment PLASMAYOU_SESSION PLASMA_DEFAULT_SHELL XDG_CONFIG_DIRS
    fi
    # turns off the rounded corners, but not for someone who has set them up
    grep -qs '^\[Round-Corners\]' "${XDG_CONFIG_HOME:-$HOME/.config}/kwinrc" ||
        export XDG_CONFIG_DIRS="${XDG_CONFIG_DIRS:-/etc/xdg}:/usr/share/plasmayou/xdg-normal"
fi
