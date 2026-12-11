# server-motd

**See a server's identity, health and services the moment you log in.**

[Configuration](docs/configuration.md) · [Install on Debian/Ubuntu](docs/install-debian.md) · [Install on Windows](docs/install-windows.md) · [Troubleshooting](docs/troubleshooting.md) · [Changelog](CHANGELOG.md) · [License](LICENSE)

[![CI](https://github.com/mookeyj79/Server-MOTD/actions/workflows/ci.yml/badge.svg)](https://github.com/mookeyj79/Server-MOTD/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/server-motd)](https://pypi.org/project/server-motd/)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)

A login banner that shows a server's identity, system health and the status of the services it runs. Pure Python 3.11+ (`psutil` is the only required dependency), on Debian/Ubuntu and Windows.

<!-- sample-output -->
```text
┌──────────────────────────────────────────────────────────────┐
│ media-box                                                    │
├──────────────────────────────────────────────────────────────┤
│ Uptime                                                       │
│ Uptime  3d 4h 5m                                             │
│                                                              │
│ Sonarr                                                       │
│ Queue     5 (errors)                                         │
│ Missing   12                                                 │
│ Health    Indexers unavailable due to failures: NZBgeek      │
│ Upcoming  2                                                  │
│                                                              │
│ Tautulli                                                     │
│ Plex       up                                                │
│ Streams    3 (1 direct play, 1 direct stream, 1 transcode)   │
│ Bandwidth  31.5 Mbps                                         │
└──────────────────────────────────────────────────────────────┘
```

Bad or unreachable services never block your login: a failing module shows `UNAVAILABLE: <reason>` and the rest still print.

## Install

```bash
pipx install server-motd
```

This needs Python 3.11 or newer and installs the `server-motd` command. It reads a TOML config; nothing runs at login until you hook it in (see [Run it at login](#run-it-at-login)).

Try it with a two-module config:

```bash
printf 'title = "my-server"\n\n[[modules]]\nkind = "uptime"\n\n[[modules]]\nkind = "memory"\n' > config.toml
server-motd --config config.toml check
# ok    Uptime
# ok    Memory
server-motd --config config.toml
```

The second command prints a box titled `my-server` with your uptime and memory use.

## What it shows

- System modules: `ips`, `uptime`, `load` (Linux only; use `cpu` on Windows), `cpu`, `memory`, `disks`, `logins`, `processes`, `updates` (pending updates and reboot-required, on Ubuntu)
- Service modules: `tautulli`, `qbittorrent`, `sabnzbd`, `rtorrent`, `sonarr`, `radarr`, `lidarr`
- Several named instances of any service (for example two Sonarrs)
- TOML config with `${ENV_VAR}` and `*_file` secrets
- Built-in ANSI renderer: two-column boxed layout on wide terminals, box styles `single`, `double`, `rounded` and `ascii`, optional figlet banner (`pipx install "server-motd[figlet]"`), and your own 24-bit colors (see [Colors](#colors))

## Requirements

- Python 3.11 or newer (CI covers 3.11 to 3.14)
- Debian/Ubuntu (login hook via `update-motd.d`) or Windows (PowerShell profile hook)
- For the Debian install: Ansible (`ansible-core`) on the controller

## Quick start

For a real server, start from [docs/example-config.toml](docs/example-config.toml), saved as `config.toml`:

```bash
server-motd --config config.toml check   # validate and probe
server-motd --config config.toml         # render once
```

Without `--config`, it reads `/etc/server-motd/config.toml` on Linux, or `%APPDATA%\server-motd\config.toml` then `%ProgramData%\server-motd\config.toml` on Windows. `server-motd check --no-probe` validates the config without contacting any service. Other flags: `--width <cols>`, `--color auto|always|never`, `--colors <file>`, `--verbose`.

The [example config](docs/example-config.toml) covers every module kind; the [configuration reference](docs/configuration.md) lists each option and [secrets](docs/secrets.md) covers API keys and passwords.

## Colors

By default the box uses your terminal's own colors: green for OK, yellow for a warning, red for critical or unavailable. An optional `[colors]` table sets any part to a `#rrggbb` color instead, your own set or a color theme's, on any terminal with 24-bit color. Parts you leave out keep their default.

```toml
[colors]
border = "#7a6a5a"
ok = "#5f8f4e"
```

Put the table in `config.toml`, or keep a color set in a file of its own and lay it over the config's colors with `--colors <file>`:

```bash
server-motd --config config.toml --colors colors.toml
```

The keys are `border`, `title`, `heading`, `label`, `info`, `ok`, `warn`, `crit` and `unavailable`; see [Colors](docs/configuration.md#colors) in the configuration reference. Colors are not in a release yet: they are listed under [Unreleased](CHANGELOG.md#unreleased) and ship in the next version.

## Run it at login

```mermaid
flowchart LR
    login[Login] --> hook["update-motd.d hook<br/>or PowerShell profile"]
    hook --> config[config.toml]
    config --> modules["Modules, run in parallel<br/>3 s each, 6 s in all"]
    modules --> box[MOTD box]
    modules -. "failed or timed out" .-> unavailable["UNAVAILABLE: reason"]
    unavailable --> box
```

A module that fails shows its reason in place, and the login run always exits 0, so a broken service never blocks a login.

**Debian/Ubuntu:** the bundled Ansible role, `ansible/roles/server_motd`, sets up a service user, a virtualenv, `/etc/server-motd/config.toml` and an `update-motd.d` hook. Write a playbook that applies the role with your `server_motd_config`, then run:

```bash
ANSIBLE_ROLES_PATH=ansible/roles ansible-playbook -i <host>, <playbook>.yml
```

Set `server_motd_state: absent` to remove it. Full guide: [docs/install-debian.md](docs/install-debian.md).

**Windows:** add a block to your PowerShell profiles:

```powershell
pipx install server-motd
server-motd install-profile   # undo with: server-motd uninstall-profile
```

Full guide: [docs/install-windows.md](docs/install-windows.md).

## Documentation

- [Install on Debian/Ubuntu (Ansible)](docs/install-debian.md)
- [Install on Windows (pipx)](docs/install-windows.md)
- [Configuration reference](docs/configuration.md) and a complete [example config](docs/example-config.toml)
- [Secrets](docs/secrets.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Migrating from v1](docs/migrating-from-v1.md)
- [Releasing](docs/releasing.md), [glossary](GLOSSARY.md), [decisions](docs/adr/), [research notes](docs/research/)

## Development

```bash
python -m pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy
pytest
python -m build
```

CI ([ci.yml](.github/workflows/ci.yml)) runs these on Linux (Python 3.11 to 3.14) and Windows (3.11 and 3.14), plus `ansible-lint`, `actionlint`, and end-to-end runs of the Ansible role and MOTD hook. The README sample above is checked against real output by `tests/test_docs.py`; refresh it with `UPDATE_GOLDEN=1 pytest tests/test_docs.py`. Releases are tag-driven and publish to PyPI, see [docs/releasing.md](docs/releasing.md) and [CHANGELOG.md](CHANGELOG.md).

Bugs and ideas go in [GitHub Issues](https://github.com/mookeyj79/Server-MOTD/issues); pull requests should pass CI.

## License

GPL-3.0, see [LICENSE](LICENSE).

## Credits

- Based on and inspired by https://github.com/ryanleonard1/PlexMOTD
- Further enhanced by l3uddz https://github.com/Cloudbox/Cloudbox-MOTD
