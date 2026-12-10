"""Turns-to-goal table, ledger rules and whole-fleet planning."""

from pathlib import Path

import pytest

from skyroute.airspace.link import Link
from skyroute.airspace.network import Airspace
from skyroute.airspace.zone import Zone, ZoneRole
from skyroute.charts.reader import ChartReader
from skyroute.flight.route import Hop, Route
from skyroute.planning.distance import TurnsToGoal
from skyroute.planning.fleet import FleetPlanner
from skyroute.planning.ledger import Ledger

MAPS = Path(__file__).resolve().parent.parent / "maps"

OPTIMUM = {
    "easy/01_linear_path": 4,
    "easy/02_simple_fork": 4,
    "easy/03_basic_capacity": 4,
    "medium/01_dead_end_trap": 8,
    "medium/02_circular_loop": 10,
    "medium/03_priority_puzzle": 6,
    "hard/01_maze_nightmare": 13,
    "hard/02_capacity_hell": 16,
    "hard/03_ultimate_challenge": 26,
    "challenger/01_the_impossible_dream": 43,
}


def load(name: str) -> tuple[Airspace, int]:
    """Read one of the shipped maps."""
    reader = ChartReader(MAPS / f"{name}.txt")
    return reader.airspace(), reader.fleet_size()


def plan_turns(space: Airspace, fleet: int) -> int:
    """Plan the fleet and return the number of turns it needs."""
    routes = FleetPlanner(space, fleet).plan()
    assert routes is not None
    return max(route.arrival for route in routes)


def test_challenger_entry_latency_is_nineteen() -> None:
    """The challenger start is 19 turns from the end, as in the subject."""
    space, _ = load("challenger/01_the_impossible_dream")
    assert TurnsToGoal(space).turns(space.start.name) == 19


def test_priority_path_wins_the_tie() -> None:
    """Equal lengths are broken in favour of priority zones."""
    space, _ = load("medium/03_priority_puzzle")
    goal = TurnsToGoal(space)
    assert goal.rank("start") == (4, -2)
    assert goal.turns("slow_path1") == 3


def test_blocked_zone_has_no_distance(tmp_path: Path) -> None:
    """A blocked zone, and a zone only behind it, get no distance."""
    chart = tmp_path / "wall.txt"
    chart.write_text("nb_drones: 1\nstart_hub: s 0 0\n"
                     "hub: wall 1 0 [zone=blocked]\nend_hub: e 2 0\n"
                     "connection: s-wall\nconnection: wall-e\n")
    goal = TurnsToGoal(ChartReader(chart).airspace())
    assert goal.turns("wall") is None
    assert goal.turns("s") is None


def test_ledger_zone_capacity() -> None:
    """A zone accepts bookings up to its max_drones, turn by turn."""
    ledger = Ledger()
    hub = Zone("hub", 0, 0, max_drones=2)
    ledger.book_zone("hub", 3)
    assert ledger.zone_has_room(hub, 3)
    ledger.book_zone("hub", 3)
    assert not ledger.zone_has_room(hub, 3)
    assert ledger.zone_has_room(hub, 4)


def test_ledger_start_is_unlimited() -> None:
    """The start zone never runs out of room."""
    ledger = Ledger()
    pad = Zone("pad", 0, 0, role=ZoneRole.START)
    for _ in range(100):
        ledger.book_zone("pad", 1)
    assert ledger.zone_has_room(pad, 1)


def test_ledger_link_is_shared_both_ways() -> None:
    """A link booked as a-b is also full when used as b-a."""
    ledger = Ledger()
    ledger.book_link(Link("a", "b"), 2)
    assert not ledger.link_has_room(Link("b", "a"), 2)
    assert ledger.link_has_room(Link("a", "b"), 3)


def test_book_route_frees_restricted_link_on_landing() -> None:
    """A restricted move books the link at take off, the zone on landing."""
    ledger = Ledger()
    lane = Link("pad", "roof")
    route = Route(1, [Hop(1, lane, "roof", in_transit=True),
                      Hop(2, lane, "roof")])
    ledger.book_route(route, "pad")
    assert ledger.link_load(lane, 1) == 1
    assert ledger.link_load(lane, 2) == 0
    assert ledger.zone_load("roof", 1) == 0
    assert ledger.zone_load("roof", 2) == 1


def test_book_route_books_waiting_turns() -> None:
    """A drone waiting between two hops keeps its zone booked."""
    ledger = Ledger()
    route = Route(1, [Hop(1, Link("pad", "hub"), "hub"),
                      Hop(4, Link("hub", "dock"), "dock")])
    ledger.book_route(route, "pad")
    assert [ledger.zone_load("hub", turn) for turn in range(1, 5)] == \
        [1, 1, 1, 0]


@pytest.mark.parametrize("name", [name for name in OPTIMUM
                                  if not name.startswith("challenger")])
def test_within_a_quarter_of_optimum(name: str) -> None:
    """Every graded map stays within 1.25 times its optimum."""
    space, fleet = load(name)
    assert plan_turns(space, fleet) <= OPTIMUM[name] * 1.25


@pytest.mark.parametrize("name", list(OPTIMUM))
def test_reaches_the_optimum(name: str) -> None:
    """Every shipped map, the challenger included, reaches its optimum."""
    space, fleet = load(name)
    assert plan_turns(space, fleet) == OPTIMUM[name]


def test_horizon_is_widened_when_too_short() -> None:
    """A horizon that is far too short is widened until a plan fits."""
    space, fleet = load("hard/02_capacity_hell")
    planner = FleetPlanner(space, fleet)
    planner.horizon = lambda: 3  # type: ignore[method-assign]
    routes = planner.plan()
    assert routes is not None
    assert max(route.arrival for route in routes) == 16


def test_one_drone_takes_the_shortest_time() -> None:
    """A lone drone takes the fastest path, through the priority zones."""
    space, _ = load("medium/03_priority_puzzle")
    routes = FleetPlanner(space, 1).plan()
    assert routes is not None
    assert [hop.place for hop in routes[0].hops] == \
        ["fast_junction", "fast_path", "merge_point", "goal"]
