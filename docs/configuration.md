# Configuration reference

The config is a TOML file. Top-level keys, then an ordered `[[modules]]` array; modules render in the order written. A complete working file is [example-config.toml](example-config.toml).

```toml
title = "media-box"   # banner text, default: the hostname
box = "single"        # single | double | rounded | heavy | ascii (default single)

[colors]              # optional, see Colors below
ok = "#5f8f4e"

[[modules]]
kind = "uptime"
```

Every module entry accepts:

| Key | Meaning |
| --- | --- |
| `kind` | Required. One of the kinds below. |
| `name` | Title shown for the module (default: the kind's own title). Give instances of the same kind distinct names. |
| `enabled` | `false` skips the module (default `true`). |

A key a module does not support is an error for that module only (shown as `UNAVAILABLE: invalid config: ...`); the others still render.

## Colors

By default the MOTD uses your terminal's own colors: values are green when OK, yellow for a warning and red when critical or unavailable, and titles are bold. A `[colors]` table sets any of its parts to a `#rrggbb` color instead, so the banner can match your terminal's color theme or any colors you like, which needs a terminal with 24-bit color (most current ones, including Windows Terminal). A part you leave out keeps its default. Version 0.1.2 and older ignore this table and have no `--colors` option.

| Key | Part | Default |
| --- | --- | --- |
| `border` | The box lines | uncolored |
| `title` | The banner (bold) | bold |
| `heading` | Each module's title (bold) | bold |
| `label` | Row labels (`Uptime`, `Queue`) | uncolored |
| `info` | Values with no status | uncolored |
| `ok` | OK values | green |
| `warn` | Values at or above `warn` | yellow |
| `crit` | Values at or above `crit` | red |
| `unavailable` | `UNAVAILABLE: ...` rows | red |

`--colors <file>` reads a `[colors]` table from another TOML file, laid over the config's own key by key. That keeps a color set in a file of its own, one you wrote or one that came with a color theme, so you can switch sets without editing `config.toml`. A file that is missing or invalid is a warning, and the config's colors are used.

`--color never`, or output that is not a terminal, prints no color at all. An unknown key or a value that is not `#rrggbb` is skipped with a warning, and `check` fails on it.

## System modules

`warn` and `crit` are optional numbers: a value at or above the limit gets that status (`warn` must not exceed `crit`).

| Kind | Shows | Options |
| --- | --- | --- |
| `ips` | Address per network interface (loopback and link-local skipped) | none |
| `uptime` | Time since boot | none |
| `load` | 1/5/15 minute load average (Linux only) | `warn`, `crit` on the 1-minute load per core |
| `cpu` | CPU use in percent (use this on Windows) | `warn`, `crit` on percent |
| `memory` | RAM and swap usage | `warn`, `crit` on RAM percent |
| `disks` | Usage per mounted filesystem | `warn`, `crit` on percent used |
| `logins` | Logged-in sessions | `warn`, `crit` on the session count (colors every session row) |
| `processes` | Process count | `warn`, `crit` on the count |
| `updates` | Pending updates and reboot-required (Ubuntu: reads files from `update-notifier-common`) | `updates_file` (default `/var/lib/update-notifier/updates-available`), `reboot_file` (default `/var/run/reboot-required`) |

## Service modules

Secrets (`api_key`, `password`) accept `${ENV_VAR}` or a `*_file` variant; see [secrets](secrets.md). Each module makes a few cheap requests with short timeouts.

`url` is the service's base address: `http://` or `https://`, a host, and optionally a port and a path prefix for a reverse proxy (`https://example.com/sonarr`). Leave out the API path; the module adds it. A url without a scheme, or with a query or fragment, is invalid config, which `check --no-probe` reports.

| Kind | Options | Shows |
| --- | --- | --- |
| `tautulli` (2.18 or newer) | `url`, `api_key` (required) | Plex status, stream counts by decision, bandwidth |
| `qbittorrent` | `url` (required); `username`, `password` (optional) | Rates and torrent counts by state |
| `sabnzbd` | `url`, `api_key` (required) | Speed, queue and remaining size, lifetime total |
| `rtorrent` | `scgi` (required): `host:port` or `unix:/path/to/socket` (no unix sockets on Windows) | Rates and torrent counts by state |
| `sonarr`, `radarr`, `lidarr` | `url`, `api_key` (required); `warn`, `crit` (integers, on the Missing count); `calendar_days` (default 7) | Queue, Missing, Health, Upcoming |

rTorrent is reached over SCGI directly (configure `network.scgi.open_port` or `open_local` in rTorrent), not through ruTorrent's HTTP.

Tautulli bandwidth is shown assuming Tautulli reports kilobits per second. That unit is unverified; see [troubleshooting](troubleshooting.md#known-limitation).

### Several instances

```toml
[[modules]]
kind = "sonarr"
name = "Sonarr"
url = "http://localhost:8989"
api_key = "${SONARR_API_KEY}"

[[modules]]
kind = "sonarr"
name = "Sonarr 4K"
url = "http://localhost:8990"
api_key = "${SONARR_4K_API_KEY}"
```

## Command line

```text
server-motd [--config FILE] [--width N] [--color auto|always|never] [--colors FILE] [--verbose]
server-motd check [--config FILE] [--colors FILE] [--verbose] [--no-probe]
server-motd install-profile | uninstall-profile
```
