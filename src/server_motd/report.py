"""The MOTD pipeline: config file in, one ordered Outcome per Instance out.

`collect` reads the config once, validates the settings and every Instance,
fetches the modules concurrently within a `Budget` (unless `probe=False`) and
returns a Report. A module that raises, or is still running at its deadline,
becomes an UNAVAILABLE Outcome.
Rendering and `check` are both presentations of a Report.
"""

from __future__ import annotations

import dataclasses
import socket
import tomllib
import traceback as tb
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from server_motd import config, deadline
from server_motd.config import BadEntry, ConfigError, ModuleSpec
from server_motd.deadline import Budget
from server_motd.failure import Failure, FailureKind, classify
from server_motd.model import Module, Result, Row, Status
from server_motd.modules import REGISTRY
from server_motd.render import BOX_STYLES, COLOR_KEYS, HEX_COLOR


@dataclass(frozen=True)
class Outcome:
    """One enabled Instance: its title, and what it showed or why it failed.

    `result` is the Result to render: the module's own, or an UNAVAILABLE one
    built from `failure`. It is None only when the report was not probed and
    the Instance built cleanly.
    """

    title: str
    result: Result | None
    failure: Failure | None = None
    traceback: str | None = None


@dataclass(frozen=True)
class Report:
    title: str  # the banner: `title` from the config, else the host name
    box: str  # a key of render.BOX_STYLES
    outcomes: list[Outcome]
    warnings: list[str] = field(default_factory=list)  # settings problems
    colors: dict[str, str] = field(default_factory=dict)  # valid `[colors]` only

    @property
    def results(self) -> list[Result]:
        return [o.result for o in self.outcomes if o.result is not None]

    @property
    def failed(self) -> bool:
        return bool(self.warnings) or any(o.failure for o in self.outcomes)


def unavailable(title: str, failure: Failure) -> Result:
    row = Row("Status", f"UNAVAILABLE: {failure.reason}", Status.UNAVAILABLE)
    return Result([row], title)


def collect(
    path: Path | None,
    *,
    probe: bool = True,
    budget: Budget | None = None,
    colors_file: Path | None = None,
) -> Report:
    """Build the Report for the config at `path` (or the discovered one).

    File-level config problems raise ConfigError. Everything about a single
    Instance, including its config errors, lands in its Outcome. `budget`
    defaults to `deadline.DEFAULT_BUDGET`. `colors_file` is a TOML file whose
    `[colors]` table overrides the config's, key by key; a problem with it is
    a settings warning, never an error.
    """
    loaded = config.load(path)
    warnings: list[str] = []
    box = loaded.settings.box
    if box not in BOX_STYLES:
        warnings.append(f"unknown box style '{box}', using single")
        box = "single"
    title = loaded.settings.title or socket.gethostname()
    raw_colors = dict(loaded.settings.colors)
    if colors_file is not None:
        raw_colors.update(_read_colors_file(colors_file, warnings))
    colors = _colors(raw_colors, warnings)

    slots: list[Outcome | tuple[str, Module]] = []
    for entry in loaded.entries:
        if isinstance(entry, BadEntry):
            slots.append(
                _failed(entry.label, FailureKind.INVALID_CONFIG, entry.message)
            )
        elif entry.enabled:
            slots.append(_build(entry))

    to_run = [s[1] for s in slots if isinstance(s, tuple)]
    if probe:
        fetched = iter(_fetch_all(to_run, budget or deadline.DEFAULT_BUDGET))
        outcomes = [
            s if isinstance(s, Outcome) else _finish(s[0], next(fetched)) for s in slots
        ]
    else:
        outcomes = [s if isinstance(s, Outcome) else Outcome(s[0], None) for s in slots]
    return Report(title, box, outcomes, warnings, colors)


def _read_colors_file(path: Path, warnings: list[str]) -> dict[str, object]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        warnings.append(f"cannot read colors file {path}: {exc.strerror}")
        return {}
    except tomllib.TOMLDecodeError as exc:
        warnings.append(f"colors file {path}: {exc}")
        return {}
    table = data.get("colors", {})
    if not isinstance(table, dict):
        warnings.append(f"colors file {path}: 'colors' must be a table")
        return {}
    return table


def _colors(raw: dict[str, object], warnings: list[str]) -> dict[str, str]:
    """Keep the valid `[colors]` entries; warn about the rest (default kept)."""
    colors: dict[str, str] = {}
    for key, value in raw.items():
        if key not in COLOR_KEYS:
            warnings.append(f"unknown color '{key}', ignored")
        elif not isinstance(value, str) or not HEX_COLOR.match(value):
            warnings.append(f"color '{key}' must be \"#rrggbb\", using the default")
        else:
            colors[key] = value
    return colors


def _fetch_all(modules: list[Module], budget: Budget) -> list[deadline.Settled]:
    """Fetch every module concurrently, each bounded by the budget."""
    dl = budget.deadline()
    return deadline.settle([(partial(m.fetch, dl), dl) for m in modules])


def _build(spec: ModuleSpec) -> Outcome | tuple[str, Module]:
    kind = REGISTRY.get(spec.kind)
    title = spec.name or (kind.title if kind else spec.kind)
    if kind is None:
        return _failed(title, FailureKind.INVALID_CONFIG, f"unknown kind '{spec.kind}'")
    try:
        module = kind.factory(spec)
        spec.done()
    except ConfigError as exc:
        return _failed(title, FailureKind.INVALID_CONFIG, str(exc))
    return title, module


def _failed(
    title: str, kind: FailureKind, detail: str, traceback: str | None = None
) -> Outcome:
    failure = Failure(kind, detail)
    return Outcome(title, unavailable(title, failure), failure, traceback)


def _finish(title: str, fetched: deadline.Settled) -> Outcome:
    if not fetched.done:
        return _failed(title, FailureKind.TIMED_OUT, "")
    if fetched.error is not None:
        f = classify(fetched.error)
        trace = "".join(tb.format_exception(fetched.error))
        return _failed(title, f.kind, f.detail, trace)
    result: Result = fetched.value
    return Outcome(title, dataclasses.replace(result, title=title))
