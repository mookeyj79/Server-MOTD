"""Layout, banner, box styles and colour through the CLI seam (ticket #18)."""

from __future__ import annotations

import re
import sys
import types
from collections.abc import Callable
from pathlib import Path

import pytest

from server_motd.config import ModuleSpec
from server_motd.deadline import Deadline
from server_motd.model import Result, Row, Status
from server_motd.modules import REGISTRY, Kind
from tests.conftest import Run

RunCli = Callable[..., Run]
WriteConfig = Callable[[str], Path]
Golden = Callable[[str, str], None]


class Stub:
    """Fixed content: one row per status, one overlong value."""

    def __init__(self, spec: ModuleSpec) -> None:
        pass

    def fetch(self, deadline: Deadline) -> Result:
        return Result(
            [
                Row("Info", "plain"),
                Row("Fine", "all good", Status.OK),
                Row("Hmm", "getting full", Status.WARN),
                Row("Bad", "on fire", Status.CRIT),
                Row("Long", "x" * 70),
            ],
        )


@pytest.fixture(autouse=True)
def stub_kind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(REGISTRY, "stub", Kind(Stub, "Stub"))


CONFIG = 'title = "media-box"\n' + "".join(
    f'[[modules]]\nkind = "stub"\nname = "{n}"\n' for n in ("Alpha", "Beta", "Gamma")
)


@pytest.mark.parametrize("width", [110, 80, 50])
def test_layout_golden(
    run_cli: RunCli, write_config: WriteConfig, assert_golden: Golden, width: int
) -> None:
    cfg = write_config(CONFIG)
    r = run_cli("--config", str(cfg), "--width", str(width), "--color", "never")
    assert r.code == 0
    assert_golden(f"layout-{width}.txt", r.out)
    assert {len(line) for line in r.out.splitlines()} == {width}


def test_two_columns_only_when_wide(run_cli: RunCli, write_config: WriteConfig) -> None:
    cfg = write_config(CONFIG)
    wide = run_cli("--config", str(cfg), "--width", "70", "--color", "never").out
    narrow = run_cli("--config", str(cfg), "--width", "69", "--color", "never").out
    assert "┬" in wide
    assert "┬" not in narrow


def test_ascii_box_has_no_box_drawing(
    run_cli: RunCli, write_config: WriteConfig, assert_golden: Golden
) -> None:
    cfg = write_config('box = "ascii"\n' + CONFIG)
    r = run_cli("--config", str(cfg), "--width", "90", "--color", "never")
    assert not re.search("[─-╿]", r.out)
    assert_golden("layout-ascii.txt", r.out)


def test_unknown_box_style_falls_back_with_warning(
    run_cli: RunCli, write_config: WriteConfig
) -> None:
    cfg = write_config('box = "bogus"\n' + CONFIG)
    r = run_cli("--config", str(cfg), "--width", "90", "--color", "never")
    assert r.code == 0
    assert "bogus" in r.err
    assert "media-box" in r.out


def test_banner_uses_figlet_when_available(
    run_cli: RunCli,
    write_config: WriteConfig,
    monkeypatch: pytest.MonkeyPatch,
    assert_golden: Golden,
) -> None:
    fake = types.ModuleType("pyfiglet")
    fake.figlet_format = lambda text, **kw: "ART1\nART2\n\n"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyfiglet", fake)
    cfg = write_config(CONFIG)
    r = run_cli("--config", str(cfg), "--width", "80", "--color", "never")
    assert "ART1" in r.out
    assert "media-box" not in r.out
    assert_golden("layout-figlet.txt", r.out)


def test_banner_plain_when_figlet_too_wide(
    run_cli: RunCli, write_config: WriteConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = types.ModuleType("pyfiglet")
    fake.figlet_format = lambda text, **kw: "#" * 200  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyfiglet", fake)
    cfg = write_config(CONFIG)
    r = run_cli("--config", str(cfg), "--width", "80", "--color", "never")
    assert "media-box" in r.out
    assert "#" * 20 not in r.out


def test_color_never_has_no_escapes_and_always_maps_status(
    run_cli: RunCli, write_config: WriteConfig
) -> None:
    cfg = write_config(CONFIG)
    never = run_cli("--config", str(cfg), "--width", "90", "--color", "never")
    assert "\x1b" not in never.out
    always = run_cli("--config", str(cfg), "--width", "90", "--color", "always").out
    for code in ("32", "33", "31"):
        assert f"\x1b[{code}m" in always


COLORS = """
[colors]
border = "#010203"
title = "#040506"
heading = "#070809"
label = "#0a0b0c"
ok = "#0d0e0f"
"""


def test_colors_table_paints_each_part_in_24_bit(
    run_cli: RunCli, write_config: WriteConfig
) -> None:
    cfg = write_config(CONFIG + COLORS)
    out = run_cli("--config", str(cfg), "--width", "90", "--color", "always").out
    lines = out.splitlines()
    assert lines[0].startswith("\x1b[38;2;1;2;3m┌")
    assert "\x1b[1;38;2;4;5;6mmedia-box\x1b[0m" in out
    assert "\x1b[1;38;2;7;8;9mAlpha\x1b[0m" in out
    assert "\x1b[38;2;10;11;12mFine\x1b[0m" in out
    assert "\x1b[38;2;13;14;15mall good\x1b[0m" in out
    # Parts the table leaves out keep the terminal's own colours.
    assert "\x1b[33mgetting full\x1b[0m" in out
    assert "\x1b[31mon fire\x1b[0m" in out


def test_colors_table_is_ignored_without_colour(
    run_cli: RunCli, write_config: WriteConfig
) -> None:
    cfg = write_config(CONFIG + COLORS)
    out = run_cli("--config", str(cfg), "--width", "90", "--color", "never").out
    plain = run_cli(
        "--config", str(write_config(CONFIG)), "--width", "90", "--color", "never"
    ).out
    assert out == plain


def test_bad_colors_fall_back_with_warning(
    run_cli: RunCli, write_config: WriteConfig
) -> None:
    bad = '\n[colors]\nok = "green"\nwarn = 3\nsparkle = "#ffffff"\n'
    cfg = write_config(CONFIG + bad)
    r = run_cli("--config", str(cfg), "--width", "90", "--color", "always")
    assert r.code == 0
    assert "color 'ok'" in r.err
    assert "color 'warn'" in r.err
    assert "unknown color 'sparkle'" in r.err
    assert "\x1b[32mall good\x1b[0m" in r.out
    assert "\x1b[33mgetting full\x1b[0m" in r.out
    check = run_cli("--config", str(cfg), "check", "--no-probe")
    assert check.code == 1
    assert "FAIL  settings: unknown color 'sparkle', ignored" in check.out


def test_colors_must_be_a_table(run_cli: RunCli, write_config: WriteConfig) -> None:
    cfg = write_config('colors = "#ffffff"\n' + CONFIG)
    r = run_cli("--config", str(cfg), "check", "--no-probe")
    assert r.code == 1
    assert "'colors' must be a table" in r.out + r.err


def test_colors_file_overrides_the_config_key_by_key(
    run_cli: RunCli, write_config: WriteConfig, tmp_path: Path
) -> None:
    cfg = write_config(CONFIG + COLORS)
    theme = tmp_path / "theme.toml"
    theme.write_text('[colors]\nok = "#101112"\nwarn = "#131415"\n')
    args = ("--config", str(cfg), "--colors", str(theme), "--width", "90")
    out = run_cli(*args, "--color", "always").out
    assert "\x1b[38;2;16;17;18mall good\x1b[0m" in out  # file wins
    assert "\x1b[38;2;19;20;21mgetting full\x1b[0m" in out  # file adds
    assert "\x1b[38;2;10;11;12mFine\x1b[0m" in out  # config kept


def test_bad_colors_file_warns_and_still_renders(
    run_cli: RunCli, write_config: WriteConfig, tmp_path: Path
) -> None:
    cfg = write_config(CONFIG)
    missing = tmp_path / "absent.toml"
    r = run_cli("--config", str(cfg), "--colors", str(missing), "--color", "always")
    assert r.code == 0
    assert "cannot read colors file" in r.err
    assert "\x1b[32mall good\x1b[0m" in r.out
    broken = tmp_path / "broken.toml"
    broken.write_text("[colors\n")
    check = run_cli(
        "--config", str(cfg), "check", "--no-probe", "--colors", str(broken)
    )
    assert check.code == 1
    assert "colors file" in check.out
