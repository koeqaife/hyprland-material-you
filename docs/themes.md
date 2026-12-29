# Themes

PlasmaYou fills in its templates every time the colors change. `plasmayouctl reload_colors` does it right away.

| Folder | What's in it |
| --- | --- |
| `/usr/share/plasmayou/templates` | The templates that come with PlasmaYou |
| `~/.config/plasmayou/templates` | Your own templates |
| `~/.cache/plasmayou/colors` | The finished files |

## Terminals

Turning on the theme for Kitty, Alacritty or WezTerm replaces its whole config, in normal Plasma too. Your own file waits next to it, with `.plasmayou-bak` at the end of its name, and comes back when you turn the theme off.

WezTerm only looks there when you have no `~/.wezterm.lua`. If you have one, move it to `~/.config/wezterm/wezterm.lua` first.

To have your keys and fonts together with the colors, make your own template and add them to it. For Kitty:

```sh
mkdir -p ~/.config/plasmayou/templates
cp /usr/share/plasmayou/templates/kitty.conf ~/.config/plasmayou/templates/
```

## Telegram

1. Turn on Telegram in the settings, under Configs.
2. In Telegram, open **Chat Settings**, then the three dots, **Create new theme** and **Import existing theme**.
3. Pick `~/.cache/plasmayou/colors/theme.tdesktop-theme`.

Import it again when the colors have changed.

## Discord

This works with clients that have a custom CSS file, like Vencord or Equibop. The command replaces that file, and from then on it's replaced every time the colors change. So move your own CSS out of it first, into a file in the client's `themes` folder:

```sh
ln -f ~/.cache/plasmayou/colors/compiled/material-discord.css ~/.config/equibop/settings/quickCss.css
```

## Templates

A template is a text file with tags in it. If yours has the same name as one from PlasmaYou, yours is used. Keep the `post` tags in that case, because other parts need them.

| Tag | What it becomes |
| --- | --- |
| `<primary>` | A color, like `#cfbcff`. All names are in `~/.cache/plasmayou/colors/colors.json` |
| `<primaryDark>`, `<primaryLight>` | The same color, but always from the dark or the light theme |
| `<primary.strip>` | Without the `#` |
| `<primary.rgb>` | `207,188,255` |
| `<primary.lighten(20)>`, `<primary.darken(20)>` | 20% lighter or darker, whole numbers only |
| `<primary.mix(background, 0.5)>` | Mixed with another color, from 0.0 to 1.0 |
| `<var:colorScheme>` | `dark` or `light` |
| `<var:outputFolder>` | The folder with the finished files |
| `<var:wallpaper>` | The path of the wallpaper. It's empty when you've set a color, and a `project.json` with Wallpaper Engine |
| `<settings:themes.kitty>` | Skips the rest of the file while this setting is off. The names are in `/usr/lib/plasmayou/config.py` |
| `<post:compile_scss.name.css>` | Compiles the finished file from SCSS to `~/.cache/plasmayou/colors/compiled/name.css` |
| `<post:mark.telegram>` | Makes the Telegram theme from this file |

`settings` and `post` tags leave a few words behind, so put them in a comment, like `# <settings:themes.kitty>`. Other tags stay the way they are, so HTML and XML work.

PlasmaYou skips templates it can't read, and `journalctl --user -u plasmayou` shows why. It also skips hidden files, and the names `colors.json`, `colors.css` and `colors.scss`, because it makes those itself.

## Colors

To change single colors, put them into `~/.config/plasmayou/colors.json` and run `plasmayouctl reload_colors`. They have to look like `#1a1110`, without transparency:

```json
{
  "dark": {
    "background": "#1a1110",
    "onBackground": "#f1dfdb"
  },
  "light": {
    "background": "#fff8f6",
    "onBackground": "#231918"
  }
}
```
