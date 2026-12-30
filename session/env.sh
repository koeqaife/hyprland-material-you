# every plasma session runs this

# is another desktop of this user open, on a console, another screen or from far away
other=
for s in $(loginctl show-user "$(id -u)" -p Sessions --value); do
    [ "$s" = "$XDG_SESSION_ID" ] || case $(loginctl show-session "$s" -p Seat -p Type -p State) in
        *State=closing*) ;;
        *Seat=seat* | *Type=wayland* | *Type=x11*) other=$s ;;
    esac
done
# the last one may still be closing its apps. plasma doesn't start until all of that is gone, it goes back to the login
# screen. in a terminal nobody has to wait, and with another desktop open the stop would close the apps there
if [ -z "$WAYLAND_DISPLAY$DISPLAY" ]; then
    [ "$other" ] || systemctl --user stop --no-block graphical-session.target
    for _ in $(seq 150); do
        systemctl --user list-jobs | grep -q ' stop ' || break
        sleep 0.2
    done
fi

if [ -z "$PLASMAYOU_SESSION" ] && [ -x /usr/lib/plasmayou/swap-configs ]; then
    # the last one may have been ours, and ended with a reboot, a crash or a slow app
    /usr/lib/plasmayou/swap-configs out
    if systemctl --user show-environment 2>/dev/null | grep -q '^PLASMAYOU_SESSION='; then
        systemctl --user unset-environment PLASMAYOU_SESSION PLASMA_DEFAULT_SHELL XDG_CONFIG_DIRS
    fi
    # turns off the rounded corners, but not for someone who has set them up
    grep -qs '^\[Round-Corners\]' "${XDG_CONFIG_HOME:-$HOME/.config}/kwinrc" ||
        export XDG_CONFIG_DIRS="${XDG_CONFIG_DIRS:-/etc/xdg}:/usr/share/plasmayou/xdg-normal"
fi
