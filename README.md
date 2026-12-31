# PlasmaYou

> Not affiliated with or sponsored by Google, KDE or the author of HyprYou.

[![Screenshot](assets/screenshot.png "Screenshot")](assets/screenshot.png)

PlasmaYou is [HyprYou](https://github.com/koeqaife/hyprland-material-you) on KDE Plasma 6. It has the same Material You bar, sidebar, launcher and settings, but they run on KWin instead of Hyprland.

- **Its own session.** You pick PlasmaYou on the login screen. Normal Plasma keeps its panel, wallpaper, shortcuts and theme.
- **Colors from your wallpaper** for KDE, Qt and GTK apps. There are [more themes](docs/themes.md) for terminals, Telegram and Discord.
- **Automatic tiling** with ten workspaces on each monitor. Turn it off in the settings under Windows, and you have normal windows with titlebars.
- **A wallpaper for each monitor.** Those from Wallpaper Engine work too, with [a plugin](#animated-wallpapers).
- **Settings for almost everything:** monitors, input, windows, effects, shortcuts, power and more.
- **A matching lock screen and login screen.**

## Install

PlasmaYou needs Plasma 6.8 or newer, and is packaged for Arch Linux. Some of its dependencies are in the AUR, so the easiest way is an AUR helper:

```sh
git clone https://github.com/SpeeNotPee/PlasmaYou.git
cd PlasmaYou
paru -Bi .    # or: yay -Bi .
```

Then log out, and pick **PlasmaYou** as the session on the login screen.

On a laptop, closing the lid only locks PlasmaYou and turns the screen off. If yours should sleep then, like it does in normal Plasma, change it in the settings under Power.

### Update

PlasmaYou isn't in the AUR, so your AUR helper doesn't update it. Run this in the folder from above:

```sh
git restore PKGBUILD    # the last build wrote its version into it
git pull
paru -Bi .
```

With the plugin for [animated wallpapers](#animated-wallpapers), run `paru -Bi wallpaper-engine` too.

If PlasmaYou is running, log out and in again afterwards. The old version keeps running until then.

Two updates of Arch need a rebuild on your side, because these parts only work with the version they were built for:

- **KWin:** windows have square corners and no shadows until you run `paru -S --rebuild kwin-effect-rounded-corners`.
- **A new Python version, like 3.15:** PlasmaYou doesn't start until you run `paru -S --rebuild python-materialyoucolor`, and then `paru -Bi --rebuild .` in the folder from above. Normal Plasma keeps working.

### Login screen

The matching login screen is optional, and it's a theme for SDDM. Newer installations of Plasma come with Plasma Login Manager instead, which has no themes. `systemctl status display-manager` shows which one you have, and this switches to SDDM at the next start:

```sh
sudo pacman -S --needed sddm
sudo systemctl disable plasmalogin
sudo systemctl enable sddm
```

With SDDM, this turns the theme on:

```sh
printf '[Theme]\nCurrent=plasmayou\n' | sudo install -Dm644 /dev/stdin /etc/sddm.conf.d/plasmayou.conf
sudo systemctl enable --now plasmayou-login.socket
```

If `/etc/sddm.conf` has a `Current=` line too, change it there, because that file wins.

The login screen shows the wallpaper and colors of whoever logs in, from the next time they log in to PlasmaYou. It can't look into your home folder, so PlasmaYou sends it a copy through that socket. Other users can't open the copy, but they do see it on the login screen.

This brings the old login screen back the next time the computer starts:

```sh
sudo systemctl disable --now plasmayou-login.socket
sudo rm -r /etc/sddm.conf.d/plasmayou.conf /var/lib/plasmayou
```

If you changed `/etc/sddm.conf`, change it back too. And if you had Plasma Login Manager before, this switches back to it:

```sh
sudo systemctl disable sddm
sudo systemctl enable plasmalogin
```

### Animated wallpapers

For these you need Wallpaper Engine from Steam (not Steam from Flatpak), and a plugin that shows its wallpapers in Plasma. Run this in the folder from above:

```sh
paru -Bi wallpaper-engine
```

Then log out and in again. Your wallpapers from Steam show up in the settings under Wallpaper.

This is [CaptSilver's plugin](https://github.com/CaptSilver/wallpaper-engine-kde-plugin) with a few fixes, which are listed at the top of [the patch](wallpaper-engine/fixes.patch). It replaces `wallpaper-engine-kde-plugin` from the AUR. Pacman asks before it removes that one, and in normal Plasma you have to pick your wallpaper again then.

The older plugin by catsout can stay for normal Plasma. PlasmaYou only uses it when this one isn't there, because big wallpapers can hang the graphics card with it.

The wallpapers are muted, but the ones with audio bars move to your music. Each stops while a maximized or fullscreen window covers it. Some effects are still missing, the plugin has [a list of them](https://github.com/CaptSilver/wallpaper-engine-kde-plugin/wiki/Scene-Renderer).

### Uninstall

1. If you use one of the terminal themes, turn it off in the settings. That brings your own config back.
2. If you use the login screen, bring the old one back like above.
3. Log in to normal Plasma and run:

```sh
sudo pacman -Rs plasmayou-git
```

The `s` also removes what only PlasmaYou needed. One of those is KDE Rounded Corners, which would turn itself on in normal Plasma otherwise. Your PlasmaYou settings stay in `~/.config/plasmayou`.

The plugin for animated wallpapers stays too, `sudo pacman -Rs plasmayou-wallpaper-engine` removes it.

## Shortcuts

`Meta` is the Windows key. You can change all of these in the settings, and `Meta` + `F1` shows the list.

| Keys | What it does |
| --- | --- |
| `Meta`, or `Meta` + `Space` | App launcher |
| `Meta` + `W` | Sidebar |
| `Meta` + `D` | Settings |
| `Meta` + `A` | Open windows |
| `Meta` + `V` | Clipboard history |
| `Meta` + `.` | Emoji picker |
| `Meta` + `Z` | Media players |
| `Meta` + `L` | Lock screen |
| `Meta` + `Return` / `B` / `E` | Terminal / browser / files |
| `Meta` + `Q` | Close the window |
| `Meta` + `F` | Fullscreen |
| `Meta` + `T` / `G` | Floating / stack all windows, only with tiling |
| `Meta` + arrows | Focus another window |
| `Meta` + `Shift` + arrows | Resize the window, only with tiling |
| `Meta` + `1` to `0` | Switch workspace |
| `Meta` + `Shift` + `1` to `0` | Move the window to a workspace, and follow it |
| `Meta` + `Ctrl` + `1` to `0` | Move the window to a workspace, and stay |
| `Meta` + `Shift` + `S` | Screenshot of an area |
| `Meta` + `Shift` + `W` | Random default wallpaper |

You can add shortcuts of your own too. With `%n%` one becomes ten, for the keys `1` to `0`. `%n%` in the command is the number then, and for the `0` it's 10, like with the workspaces.

Your own images go into `~/Pictures/wallpapers`. With several monitors, pick one at the top of the Wallpaper page to give it its own. The others show the default one, and the colors, the lock screen and the login screen follow that one too. If it's animated, the lock screen and the login screen get their picture once no window has covered it for 15 seconds.

For scripts, `plasmayouctl help` lists the commands behind the shortcuts. It only works while PlasmaYou is running, and exits with 1 when something went wrong.

Logout, Restart and Shutdown in the power menu ask first, click again to confirm. In the clipboard history, the first click on a picture shows it, and the next one copies it.

## How normal Plasma stays normal

KDE keeps its settings in the same files for every session, so PlasmaYou swaps them. While it runs, your normal versions wait in `~/.config/plasmayou/normal`. They move back when you log out. If you shut down or restart instead, the computer crashes or an app takes long to close, they move back the next time you log in to normal Plasma.

This covers KWin, shortcuts, colors, GTK themes, the lock screen, power and input. Monitors, Wi-Fi, autostart and the settings of your apps are shared by both sessions.

When you log in again right after logging out, PlasmaYou and normal Plasma first wait until the apps from before are closed. PlasmaYou does that for up to a minute, normal Plasma for half a minute. Plasma can't start earlier and would send you back to the login screen. If you're still logged in on another screen or console, nothing gets closed there.

KDE Rounded Corners is on by default wherever it's installed. PlasmaYou keeps it off in normal Plasma, unless you have changed its settings there.

If you want to start over with PlasmaYou, delete `~/.config/plasmayou`, but only from normal Plasma. While PlasmaYou runs, your normal settings are in there.

If you edit `~/.config/plasmayou/settings.json` yourself, run `plasmayouctl sync_settings` afterwards, because the next change in the settings replaces the file. With a typo in it, PlasmaYou starts with the default settings until it's fixed, but terminal themes stay on. There's a copy in `settings.json.broken` then.

If your normal settings ever seem to be missing, log out, switch to a console with `Ctrl` + `Alt` + `F3`, log in there and run:

```sh
/usr/lib/plasmayou/swap-configs out
```

## Known limits

- Configs from HyprYou and `hyprctl` commands don't work here.
- Each user can run only one Plasma session at a time.
- Konsole keeps the colors of its own profile.
- With three or more monitors, some can end up in another place after you turn them off and on again. You can type the right position into the settings under Monitors.
- With some pairs of keyboard layouts, KWin can't tell two of the number shortcuts apart, and both do the same. With Czech or Slovak next to most others, `Meta` + `Shift` + `2` to `6` do the same as without `Shift`. With US international or Brazilian next to German, Spanish, Italian or Portuguese, it's `Meta` + `Shift` + `6` and `7`. A few rarer layouts have the same problem. While such a layout is on, the settings give these shortcuts a red outline, so choose other keys for them there.

## Building

`make` builds it and `make check` runs the tests. `sudo make install` installs it without a package, but there's no way to uninstall that, so the package is better. The PKGBUILD lists what has to be there first.

The folders `hypryou` and `hypryou-assets` keep their names, so that changes from HyprYou can be merged.

## Credits

Most of what you see is the work of [koeqaife](https://github.com/koeqaife), who made HyprYou. If you like it, you can [support them on Ko-fi](https://ko-fi.com/koeqaife). Please report problems with PlasmaYou here, not to them.

- [Krohnkite](https://codeberg.org/anametologin/krohnkite) does the tiling.
- [KDE Rounded Corners](https://github.com/matinlotfali/KDE-Rounded-Corners) does the corners, outlines and shadows.
- [Astal](https://github.com/Aylur/astal) handles Bluetooth and sound.
- [CaptSilver's plugin](https://github.com/CaptSilver/wallpaper-engine-kde-plugin) shows the wallpapers from Wallpaper Engine.
- [gtk4-layer-shell](https://github.com/wmww/gtk4-layer-shell) puts the bar on the edge of the screen.

## License

GPL-3.0, the same as HyprYou. PlasmaYou is a modified version of HyprYou 2.2.8, changed since December 2026. The Google Sans fonts are under the [SIL Open Font License](assets/fonts/OFL.txt). `wallpaper-engine/fixes.patch` is under GPL-2.0, like the plugin it changes.
