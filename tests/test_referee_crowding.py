"""Referee capacity checks on hand written routes and on real plans."""

from pathlib import Path

import pytest

from skyroute.airspace.link import Link
from skyroute.airspace.network import Airspace
from skyroute.charts.reader import ChartReader
from skyroute.flight.referee import Referee
from skyroute.flight.route import Hop, Route
from skyroute.planning.fleet import FleetPlanner

MAPS = Path(__file__).resolve().parent.parent / "maps"

MINI = """nb_drones: 3
start_hub: s 0 0
hub: a 1 0
hub: wide 1 1 [max_drones=2]
hub: r 2 0 [zone=restricted]
end_hub: e 3 0
connection: s-a
connection: a-r
connection: r-e [max_link_capacity=2]
connection: s-wide [max_link_capacity=3]
connection: wide-e
"""


@pytest.fixture
def space(tmp_path: Path) -> Airspace:
    """A tiny network with a narrow lane, a wide zone and a slow zone."""
    chart = tmp_path / "mini.txt"
    chart.write_text(MINI)
    return ChartReader(chart).airspace()


def link(space: Airspace, first: str, second: str) -> Link:
    """Return an existing link of the mini network."""
    found = space.link_between(first, second)
    assert found is not None
    return found


def via_a(space: Airspace, drone: int, turn: int) -> Route:
    """Fly s -> a -> r (two turns) -> e, leaving at ``turn``."""
    sa, ar, re_ = link(space, "s", "a"), link(space, "a", "r"), \
        link(space, "r", "e")
    return Route(drone, [Hop(turn, sa, "a"),
                         Hop(turn + 1, ar, "r", in_transit=True),
                         Hop(turn + 2, ar, "r"),
                         Hop(turn + 3, re_, "e")])


def via_wide(space: Airspace, drone: int, turn: int, wait: int = 0) -> Route:
    """Fly s -> wide -> e, leaving at ``turn`` and waiting ``wait``."""
    return Route(drone, [Hop(turn, link(space, "s", "wide"), "wide"),
                         Hop(turn + 1 + wait, link(space, "wide", "e"), "e")])


def test_single_file_is_legal(space: Airspace) -> None:
    """Drones following each other one turn apart break no rule."""
    routes = [via_a(space, 1, 1), via_a(space, 2, 2), via_a(space, 3, 3)]
    assert Referee(space).review(routes) == []


def test_queue_on_restricted_link_is_legal(space: Airspace) -> None:
    """The subject's queue on a restricted link is legal."""
    routes = [via_a(space, 1, 1), via_a(space, 2, 2)]
    assert Referee(space).review(routes) == []


def test_wide_zone_holds_two(space: Airspace) -> None:
    """A zone with max_drones=2 may hold two drones at once."""
    routes = [via_wide(space, 1, 1, 1), via_wide(space, 2, 2, 1)]
    assert Referee(space).review(routes) == []


def test_same_turn_into_narrow_zone(space: Airspace) -> None:
    """Two drones entering a narrow zone together overflow it and its link."""
    faults = Referee(space).review([via_a(space, 1, 1), via_a(space, 2, 1)])
    assert "turn 1: link s-a carries 2 drones (max 1): D1 D2" in faults
    assert "turn 1: zone a holds 2 drones (max 1): D1 D2" in faults


def test_wide_zone_refuses_a_third(space: Airspace) -> None:
    """A third drone in a max_drones=2 zone is reported."""
    routes = [via_wide(space, 1, 1, 2), via_wide(space, 2, 2, 1),
              via_wide(space, 3, 3)]
    faults = Referee(space).review(routes)
    assert "turn 3: zone wide holds 3 drones (max 2): D1 D2 D3" in faults


def test_link_used_twice_in_a_turn(space: Airspace) -> None:
    """Two drones on a capacity-1 link in the same turn are reported."""
    routes = [via_wide(space, 1, 1), via_wide(space, 2, 1)]
    faults = Referee(space).review(routes)
    assert "turn 2: link wide-e carries 2 drones (max 1): D1 D2" in faults


def test_waiting_drone_still_holds_its_zone(space: Airspace) -> None:
    """A drone waiting in a zone still counts against its capacity."""
    sa, ar, re_ = link(space, "s", "a"), link(space, "a", "r"), \
        link(space, "r", "e")
    sleeper = Route(1, [Hop(1, sa, "a"), Hop(4, ar, "r", in_transit=True),
                        Hop(5, ar, "r"), Hop(6, re_, "e")])
    faults = Referee(space).review([sleeper, via_a(space, 2, 3)])
    assert "turn 3: zone a holds 2 drones (max 1): D1 D2" in faults


@pytest.mark.parametrize("chart", sorted(
    path for folder in ("easy", "medium", "hard", "challenger")
    for path in (MAPS / folder).glob("*.txt")
), ids=lambda path: path.stem)
def test_planner_plans_pass_the_referee(chart: Path) -> None:
    """Every plan made for a shipped map passes the referee."""
    reader = ChartReader(chart)
    space = reader.airspace()
    routes = FleetPlanner(space, reader.fleet_size()).plan()
    assert routes is not None
    assert Referee(space).review(routes) == []
