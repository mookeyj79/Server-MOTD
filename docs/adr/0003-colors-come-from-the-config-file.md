# Colors come from the config file, keyed by part

The renderer used the terminal's own ANSI colors (green, yellow, red, bold) with no way to change them, so a color theme could only reach the MOTD through the terminal's palette, and never its box lines or labels. An optional `[colors]` table now sets any part (`border`, `title`, `heading`, `label`, `info` and each status) to a `#rrggbb` color, written as a 24-bit escape code. A part left out keeps its ANSI default, so a config without the table prints exactly what it did before.

The colors live in `config.toml`, not in environment variables like `LS_COLORS`. On Debian the MOTD runs from `update-motd.d` at login, before the user's shell profile, so variables set there never reach it; the config file is also what the Ansible role already writes. Keys name the part, not a theme's role names, so any theme can map onto them. A bad key or value is a settings warning, as an unknown `box` is: the MOTD still prints, and `check` fails.
