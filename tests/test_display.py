"""Colour palette and the --visual board."""

from pathlib import Path

import pytest

from skyroute.airspace.kinds import ZoneKind
from skyroute.airspace.network import Airspace
from skyroute.charts.reader import ChartReader
from skyroute.display.board import Board
from skyroute.display.palette import RAINBOW, SPARE, Palette
from skyroute.flight.route import Hop
from skyroute.flight.timeline import Snapshot

YARD = """nb_drones: 4
start_hub: s 0 0 [color=green]
hub: a 1 0 [color=blue max_drones=2]
hub: r 2 0 [zone=restricted]
hub: p 1 1 [zone=priority]
end_hub: e 3 0 [color=red]
connection: s-a
connection: a-r
connection: r-e
connection: s-p
connection: p-e
"""


@pytest.fixture
def yard(tmp_path: Path) -> Airspace:
    """A small network with one zone of each kind that can hold drones."""
    chart = tmp_path / "yard.txt"
    chart.write_text(YARD)
    return ChartReader(chart).airspace()


def test_disabled_palette_writes_no_escape() -> None:
    """A disabled palette returns the text untouched, even for rainbow."""
    palette = Palette(enabled=False)
    assert palette.paint("goal", "red", bold=True) == "goal"
    assert palette.paint("goal", "rainbow") == "goal"


def test_no_colour_means_plain_text() -> None:
    """A zone without a color tag is written as is."""
    assert Palette().paint("hub", None) == "hub"


def test_known_colour_escape() -> None:
    """A known name gives its 24-bit escape, with bold on request."""
    palette = Palette()
    assert palette.paint("x", "red") == "\033[38;2;230;60;60mx\033[0m"
    assert palette.paint("x", "red", bold=True).startswith("\033[1;38;2;")


def test_unknown_colour_is_stable() -> None:
    """Any word is a colour: the same name always gets the same spare."""
    assert Palette.rgb("teal") == Palette.rgb("TEAL")
    assert Palette.rgb("teal") in SPARE
    assert Palette.rgb("Blue") == Palette.rgb("blue")


def test_rainbow_paints_each_letter() -> None:
    """Every letter of a rainbow name gets its own escape."""
    painted = Palette().paint("abc", "rainbow")
    assert painted.count("\033[38;2;") == 3
    red, green, blue = RAINBOW[0]
    assert painted.startswith(f"\033[38;2;{red};{green};{blue}ma")


def test_each_zone_kind_has_its_board_letter() -> None:
    """P, R and X mark the special kinds; normal zones stay blank."""
    assert {kind: kind.tag for kind in ZoneKind} == {
        ZoneKind.NORMAL: " ",
        ZoneKind.BLOCKED: "X",
        ZoneKind.RESTRICTED: "R",
        ZoneKind.PRIORITY: "P",
    }


def test_board_lists_busy_and_terminal_zones(yard: Airspace) -> None:
    """Start, end and busy zones are drawn; empty hubs are left out."""
    board = Board(yard, Palette(enabled=False))
    shot = Snapshot(1, {"s": ["D3"], "a": ["D1", "D2"]}, {"a-r": ["D4"]})
    assert board.render(shot, 4) == [
        "-- turn 1 . 0/4 delivered --",
        "    s         1/inf D3",
        "    a ##      2/2 D1 D2",
        "    e         0/inf",
        "    ~> a-r: D4",
    ]


def test_board_kind_letters_and_delivered(yard: Airspace) -> None:
    """Priority and restricted zones carry their letter; the end zone
    holds the delivered drones."""
    board = Board(yard, Palette(enabled=False))
    shot = Snapshot(3, {"p": ["D2"], "r": ["D3"]}, delivered=["D1"])
    lines = board.render(shot, 3)
    assert lines[0] == "-- turn 3 . 1/3 delivered --"
    assert "  R r #       1/1 D3" in lines
    assert "  P p #       1/1 D2" in lines
    assert lines[-1] == "    e         1/inf D1"


def test_gauge_turns_red_when_full(yard: Airspace) -> None:
    """The bar is green while there is room and red once the zone is full."""
    palette = Palette()
    board = Board(yard, palette)
    half = board.render(Snapshot(1, {"a": ["D1"]}), 2)
    full = board.render(Snapshot(2, {"a": ["D1", "D2"]}), 2)
    assert any(palette.paint("#-", "green") in line for line in half)
    assert any(palette.paint("##", "red") in line for line in full)


def test_tint_greys_links_in_transit(yard: Airspace) -> None:
    """A drone on a link is grey, a drone in a zone takes the zone colour."""
    palette = Palette()
    board = Board(yard, palette)
    link = yard.link_between("a", "r")
    assert link is not None
    flying = Hop(1, link, "r", in_transit=True)
    landed = Hop(1, link, "a")
    assert board.tint(flying) == palette.paint(flying.place, "gray")
    assert board.tint(landed) == palette.paint("a", "blue")
