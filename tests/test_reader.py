"""Map file parsing: valid maps, broken maps and their error lines."""

from pathlib import Path

import pytest

from skyroute.airspace.kinds import ZoneKind
from skyroute.charts.errors import ChartError
from skyroute.charts.reader import ChartReader
from skyroute.planning.reach import ReachMap

MAPS = Path(__file__).resolve().parent.parent / "maps"
SUBJECT_MAPS = sorted(
    path for folder in ("easy", "medium", "hard", "challenger")
    for path in (MAPS / folder).glob("*.txt")
)
INVALID_MAPS = sorted((MAPS / "invalid").glob("*.txt"))


def chart(tmp_path: Path, body: str) -> ChartReader:
    """Write ``body`` to a map file and return a reader on it."""
    path = tmp_path / "map.txt"
    path.write_text(body)
    return ChartReader(path)


@pytest.mark.parametrize("path", SUBJECT_MAPS, ids=lambda path: path.stem)
def test_subject_maps_load(path: Path) -> None:
    """Every shipped map parses and its end can be reached."""
    reader = ChartReader(path)
    space = reader.airspace()
    assert reader.fleet_size() >= 1
    assert space.start.name != space.end.name
    assert ReachMap(space).end_reachable


def test_subject_maps_totals() -> None:
    """The shipped maps hold 150 zones and 180 links in total."""
    zones = links = 0
    for path in SUBJECT_MAPS:
        space = ChartReader(path).airspace()
        zones += len(space)
        links += len(space.links)
    assert (zones, links) == (150, 180)


@pytest.mark.parametrize("path", INVALID_MAPS, ids=lambda path: path.stem)
def test_invalid_maps_fail_with_their_expected_message(path: Path) -> None:
    """Each invalid map raises the error named on its first line."""
    expected = path.read_text().splitlines()[0].removeprefix("# expect: ")
    reader = ChartReader(path)
    with pytest.raises(ChartError) as caught:
        reader.fleet_size()
        reader.airspace()
    assert expected in str(caught.value)


def test_cut_off_map_parses_but_has_no_route() -> None:
    """A valid map without a route parses, but its end is unreachable."""
    space = ChartReader(MAPS / "custom" / "01_cut_off_dock.txt").airspace()
    assert not ReachMap(space).end_reachable


def test_bom_and_windows_line_endings(tmp_path: Path) -> None:
    """A UTF-8 byte order mark and CRLF line endings are accepted."""
    path = tmp_path / "windows.txt"
    text = ("nb_drones: 2\r\nstart_hub: s 0 0 [color=green]\r\n"
            "end_hub: e 1 0\r\nconnection: s-e\r\n")
    path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    reader = ChartReader(path)
    assert reader.fleet_size() == 2
    space = reader.airspace()
    assert space.start.color == "green"
    assert space.link_between("s", "e") is not None


def test_error_reports_the_real_line_number(tmp_path: Path) -> None:
    """Comments and blank lines still count in the reported line."""
    reader = chart(tmp_path, "# header\n\nnb_drones: 2\n\n"
                             "start_hub: s 0 0\nhub: bad x 0\n")
    with pytest.raises(ChartError) as caught:
        reader.airspace()
    assert caught.value.line_no == 6


def test_metadata_in_any_order(tmp_path: Path) -> None:
    """Metadata tags may come in any order inside the brackets."""
    reader = chart(tmp_path, "nb_drones: 1\nstart_hub: s 0 0\n"
                             "hub: h 1 0 [max_drones=3 color=cyan "
                             "zone=priority]\nend_hub: e 2 0\n")
    hub = reader.airspace().zone("h")
    assert (hub.kind, hub.color, hub.max_drones) == \
        (ZoneKind.PRIORITY, "cyan", 3)


def test_terminal_capacity_is_ignored(tmp_path: Path) -> None:
    """max_drones on the start and end zones is ignored, even if bad."""
    reader = chart(tmp_path, "nb_drones: 1\n"
                             "start_hub: s 0 0 [max_drones=abc]\n"
                             "end_hub: e 1 0 [max_drones=0]\n")
    space = reader.airspace()
    assert space.start.capacity is None and space.end.capacity is None


def test_link_capacity_and_spacing(tmp_path: Path) -> None:
    """Extra spaces and a trailing comment keep the link capacity."""
    reader = chart(tmp_path, "nb_drones: 1\nstart_hub: s 0 0\n"
                             "end_hub: e 1 0\n"
                             "  connection :  s-e   [max_link_capacity=4] "
                             "# wide\n")
    link = reader.airspace().link_between("e", "s")
    assert link is not None and link.capacity == 4


@pytest.mark.parametrize("line, message", [
    ("connection: s-e-x", "connection line must be"),
    ("connection: s-", "misses a zone name"),
    ("connection: s-s", "cannot link to itself"),
    ("connection: s-e [zone=priority]", "unknown connection tag 'zone'"),
    ("connection: s-e [max_link_capacity=two]", "max_link_capacity must"),
    ("hub: h 3 3 [color=red color=blue]", "metadata tag 'color' is repeated"),
    ("hub: h 3 3 [red]", "must be key=value"),
    ("hub: h 3 3 [speed=9]", "unknown zone tag 'speed'"),
    ("nb_drones: 4", "nb_drones can only be given on the first line"),
    ("HUB: h 3 3", "unknown keyword 'HUB'"),
    ("hub h 3 3", "line must start with '<keyword>:'"),
])
def test_broken_lines(tmp_path: Path, line: str, message: str) -> None:
    """Each malformed line is reported with its message on line 4."""
    reader = chart(tmp_path, "nb_drones: 1\nstart_hub: s 0 0\n"
                             f"end_hub: e 1 0\n{line}\n")
    with pytest.raises(ChartError) as caught:
        reader.airspace()
    assert message in str(caught.value)
    assert caught.value.line_no == 4


@pytest.mark.parametrize("first, message", [
    ("", "map file is empty"),
    ("nb_drones: 0\n", "drone count must be positive"),
    ("nb_drones: lots\n", "drone count is not a number"),
    ("drones: 3\n", "first line must be 'nb_drones: <count>'"),
])
def test_bad_drone_count(tmp_path: Path, first: str, message: str) -> None:
    """A missing, zero or non numeric drone count is refused."""
    with pytest.raises(ChartError) as caught:
        chart(tmp_path, first).fleet_size()
    assert message in str(caught.value)
