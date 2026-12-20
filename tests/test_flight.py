"""Turn output, timeline replay, referee movement rules and the CLI."""

import time
from pathlib import Path

import pytest

import fly_in
from skyroute.airspace.link import Link
from skyroute.airspace.network import Airspace
from skyroute.charts.reader import ChartReader
from skyroute.flight.log import TurnLog
from skyroute.flight.referee import Referee
from skyroute.flight.route import Hop, Route
from skyroute.flight.timeline import Timeline
from skyroute.planning.fleet import FleetPlanner

MAPS = Path(__file__).resolve().parent.parent / "maps"
PUZZLE = MAPS / "medium" / "03_priority_puzzle.txt"

PUZZLE_LINES = [
    "D1-fast_junction D3-start-slow_path1",
    "D1-fast_path D2-fast_junction D3-slow_path1 D5-start-slow_path1",
    "D1-merge_point D2-fast_path D3-slow_path2 D4-fast_junction "
    "D5-slow_path1",
    "D1-goal D2-merge_point D3-merge_point D4-fast_path D5-slow_path2",
    "D2-goal D3-goal D4-merge_point D5-merge_point",
    "D4-goal D5-goal",
]

MINI = """nb_drones: 1
start_hub: s 0 0
hub: a 1 0
hub: r 2 0 [zone=restricted]
hub: w 1 1 [zone=blocked]
end_hub: e 3 0
connection: s-a
connection: a-r
connection: r-e
connection: s-w
connection: w-e
"""


def planned(path: Path) -> tuple[Airspace, list[Route]]:
    """Read a map and plan its fleet."""
    reader = ChartReader(path)
    space = reader.airspace()
    routes = FleetPlanner(space, reader.fleet_size()).plan()
    assert routes is not None
    return space, routes


@pytest.fixture
def mini(tmp_path: Path) -> Airspace:
    """A small network with a slow zone and a wall."""
    chart = tmp_path / "mini.txt"
    chart.write_text(MINI)
    return ChartReader(chart).airspace()


def lane(space: Airspace, first: str, second: str) -> Link:
    """Return an existing link of a network."""
    found = space.link_between(first, second)
    assert found is not None
    return found


def test_puzzle_turn_lines() -> None:
    """The priority puzzle prints exactly the expected turn lines."""
    _, routes = planned(PUZZLE)
    assert TurnLog(routes).lines() == PUZZLE_LINES


def test_restricted_queue_turn_lines() -> None:
    """D2 takes off on the turn D1 lands in the restricted zone."""
    _, routes = planned(MAPS / "custom" / "02_restricted_queue.txt")
    assert TurnLog(routes).lines() == [
        "D1-base-tunnel",
        "D1-tunnel D2-base-tunnel",
        "D1-exit D2-tunnel",
        "D2-exit",
    ]


def test_priority_lane_wins_a_tie() -> None:
    """Between two lanes of equal length the priority one is flown."""
    _, routes = planned(MAPS / "custom" / "03_priority_tie.txt")
    assert TurnLog(routes).lines() == ["D1-express", "D1-harbor"]


def test_idle_drones_are_left_out() -> None:
    """A drone that does not move in a turn is left out of its line."""
    hop = Hop(2, Link("s", "a"), "a")
    log = TurnLog([Route(2, [hop]), Route(1, [Hop(1, Link("s", "a"), "a")])])
    assert log.lines() == ["D1-a", "D2-a"]


def test_tint_is_applied_to_places() -> None:
    """The tint callback changes the place, never the drone name."""
    log = TurnLog([Route(1, [Hop(1, Link("s", "a"), "a")])],
                  tint=lambda hop: hop.place.upper())
    assert log.lines() == ["D1-A"]


@pytest.mark.parametrize("path", sorted(
    path for folder in ("easy", "medium", "hard")
    for path in (MAPS / folder).glob("*.txt")
), ids=lambda path: path.stem)
def test_timeline_keeps_every_drone(path: Path) -> None:
    """No drone is lost or doubled in any snapshot of the replay."""
    space, routes = planned(path)
    line = Timeline(routes, space.start.name, space.end.name)
    for turn in range(line.turns + 1):
        shot = line.at(turn)
        seen = (sum(len(names) for names in shot.zones.values())
                + sum(len(names) for names in shot.transit.values())
                + len(shot.delivered))
        assert seen == len(routes)
    assert len(line.at(line.turns).delivered) == len(routes)


def test_timeline_shows_drones_in_transit() -> None:
    """A drone halfway to a restricted zone is listed on its link."""
    space, routes = planned(PUZZLE)
    shot = Timeline(routes, space.start.name, space.end.name).at(1)
    assert shot.transit == {"start-slow_path1": ["D3"]}


def good_hops(space: Airspace) -> list[Hop]:
    """A legal flight s -> a -> r (two turns) -> e."""
    return [Hop(1, lane(space, "s", "a"), "a"),
            Hop(2, lane(space, "a", "r"), "r", in_transit=True),
            Hop(3, lane(space, "a", "r"), "r"),
            Hop(4, lane(space, "r", "e"), "e")]


def test_referee_accepts_a_legal_flight(mini: Airspace) -> None:
    """A legal flight through a restricted zone gets no fault."""
    assert Referee(mini).review([Route(1, good_hops(mini))]) == []


@pytest.mark.parametrize("broken, message", [
    ("jump", "jumps from a to e without a connection"),
    ("blocked", "enters blocked zone w"),
    ("too_fast", "reaches r in the wrong number of turns"),
    ("hover", "stays on a-r instead of landing"),
    ("never_lands", "never lands from a-r"),
    ("stuck", "is never delivered (stops in a)"),
    ("twice", "moves twice in a turn or back in time"),
    ("after_end", "moves after being delivered"),
    ("fake_link", "jumps from s to e without a connection"),
])
def test_referee_catches(mini: Airspace, broken: str, message: str) -> None:
    """Each kind of illegal move is reported by the referee."""
    sa, ar, re_ = (lane(mini, "s", "a"), lane(mini, "a", "r"),
                   lane(mini, "r", "e"))
    flights = {
        "jump": [Hop(1, sa, "a"), Hop(2, re_, "e")],
        "blocked": [Hop(1, lane(mini, "s", "w"), "w"),
                    Hop(2, lane(mini, "w", "e"), "e")],
        "too_fast": [Hop(1, sa, "a"), Hop(2, ar, "r"), Hop(3, re_, "e")],
        "hover": [Hop(1, sa, "a"), Hop(2, ar, "r", in_transit=True),
                  Hop(4, ar, "r"), Hop(5, re_, "e")],
        "never_lands": [Hop(1, sa, "a"), Hop(2, ar, "r", in_transit=True)],
        "stuck": [Hop(1, sa, "a")],
        "twice": [Hop(1, sa, "a"), Hop(1, ar, "r", in_transit=True),
                  Hop(2, ar, "r"), Hop(3, re_, "e")],
        "after_end": good_hops(mini) + [Hop(5, re_, "r", in_transit=True)],
        "fake_link": [Hop(1, Link("s", "e"), "e")],
    }
    faults = Referee(mini).review([Route(1, flights[broken])])
    assert any(message in fault for fault in faults)


def test_cli_reports_unsolvable_map(capsys: pytest.CaptureFixture[str]
                                    ) -> None:
    """An unreachable end is reported on stderr with exit status 1."""
    code = fly_in.FlyIn([str(MAPS / "custom" / "01_cut_off_dock.txt")]).run()
    assert code == 1
    assert "no route from pad to dock" in capsys.readouterr().err


def test_cli_summary_counts_in_singular(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """One drone and one turn are not written in the plural."""
    chart = tmp_path / "hop.txt"
    chart.write_text("nb_drones: 1\nstart_hub: a 0 0\nend_hub: b 1 0\n"
                     "connection: a-b\n")
    assert fly_in.FlyIn([str(chart)]).run() == 0
    assert "1 drone delivered in 1 turn\n" in capsys.readouterr().err
    assert fly_in.FlyIn([str(PUZZLE)]).run() == 0
    assert "5 drones delivered in 6 turns\n" in capsys.readouterr().err


def test_cli_delay_pauses_visual_turns(
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """--delay sleeps once per turn, and only together with --visual."""
    naps: list[float] = []
    monkeypatch.setattr(time, "sleep", naps.append)
    assert fly_in.FlyIn(["--delay", "0.5", str(PUZZLE)]).run() == 0
    assert naps == []
    assert fly_in.FlyIn(["--visual", "--delay", "0.5", str(PUZZLE)]).run() == 0
    assert naps == [0.5] * len(PUZZLE_LINES)
    capsys.readouterr()


def test_cli_stats_only_with_visual(
        capsys: pytest.CaptureFixture[str]) -> None:
    """The stats footer goes to stderr, and only for --visual runs."""
    assert fly_in.FlyIn([str(PUZZLE)]).run() == 0
    assert "stats:" not in capsys.readouterr().err
    assert fly_in.FlyIn(["--visual", str(PUZZLE)]).run() == 0
    output = capsys.readouterr()
    assert "stats:" not in output.out
    assert "stats: busiest zones: merge_point (5)" in output.err


def test_cli_redraw_keeps_every_turn_line(
        capsys: pytest.CaptureFixture[str]) -> None:
    """A redrawn frame clears the screen and repeats the lines so far."""
    app = fly_in.FlyIn(["--visual", str(PUZZLE)])
    app.options.redraw = True
    assert app.run() == 0
    frames = capsys.readouterr().out.split(fly_in.CLEAR_SCREEN)[1:]
    assert len(frames) == len(PUZZLE_LINES) + 1
    assert frames[-1].startswith("\n".join(PUZZLE_LINES) + "\n-- turn 6")


def test_cli_visual_without_terminal_never_clears(
        capsys: pytest.CaptureFixture[str]) -> None:
    """Piped output is never cleared, even with a delay."""
    app = fly_in.FlyIn(["--visual", "--delay", "0.01", str(PUZZLE)])
    assert app.run() == 0
    assert fly_in.CLEAR_SCREEN not in capsys.readouterr().out


@pytest.mark.parametrize("value", ["-1", "11", "nan"])
def test_cli_rejects_bad_delay(value: str) -> None:
    """A negative, too long or not-a-number delay stops argparse."""
    with pytest.raises(SystemExit):
        fly_in.CommandLine(["--delay", value, str(PUZZLE)])


def test_cli_reports_missing_file_or_folder(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A missing path and a folder get two different messages."""
    assert fly_in.FlyIn([str(tmp_path / "nope.txt")]).run() == 1
    assert "map file not found" in capsys.readouterr().err
    assert fly_in.FlyIn([str(tmp_path)]).run() == 1
    assert "not a file" in capsys.readouterr().err


def test_cli_reports_parse_error(capsys: pytest.CaptureFixture[str]
                                 ) -> None:
    """A parse error is reported with its line number and status 1."""
    broken = MAPS / "invalid" / "07_duplicate_zone.txt"
    code = fly_in.FlyIn([str(broken)]).run()
    assert code == 1
    assert "line 5: zone 'relay' is defined twice" in capsys.readouterr().err


def test_cli_check_keeps_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    """--check writes its report to stderr and leaves stdout alone."""
    assert fly_in.FlyIn([str(PUZZLE)]).run() == 0
    plain = capsys.readouterr().out
    assert fly_in.FlyIn(["--check", str(PUZZLE)]).run() == 0
    checked = capsys.readouterr()
    assert checked.out == plain == "\n".join(PUZZLE_LINES) + "\n"
    assert "referee: 0 faults" in checked.err
