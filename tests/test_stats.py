"""Waiting figures of a planned fleet."""

from pathlib import Path

from skyroute.airspace.link import Link
from skyroute.charts.reader import ChartReader
from skyroute.flight.route import Hop, Route
from skyroute.flight.stats import FleetStats
from skyroute.flight.timeline import Timeline
from skyroute.planning.fleet import FleetPlanner

CUSTOM = Path(__file__).resolve().parent.parent / "maps" / "custom"


def planned_stats(name: str) -> FleetStats:
    """Plan a custom map and measure it."""
    reader = ChartReader(CUSTOM / name)
    routes = FleetPlanner(reader.airspace(), reader.fleet_size()).plan()
    assert routes is not None
    return FleetStats(routes)


def test_a_drone_that_never_stops_waits_zero() -> None:
    """Moving on every turn until landing is no wait at all."""
    route = Route(1, [Hop(1, Link("s", "a"), "a"),
                      Hop(2, Link("a", "e"), "e")])
    assert FleetStats.waiting(route) == 0


def test_turns_without_a_hop_are_waits() -> None:
    """Every turn before landing that has no hop counts as a wait."""
    route = Route(2, [Hop(3, Link("s", "a"), "a"),
                      Hop(5, Link("a", "e"), "e")])
    assert FleetStats.waiting(route) == 3


def test_restricted_queue_figures() -> None:
    """In the queue only D2 waits, for the single turn D1 holds the link."""
    stats = planned_stats("02_restricted_queue.txt")
    assert [stats.waiting(route) for route in stats.routes] == [0, 1]
    assert stats.total_wait == 1
    assert stats.average_wait == 0.5
    longest = stats.longest_wait()
    assert longest is not None and longest.name == "D2"


def test_lone_drone_never_waits() -> None:
    """A single drone flies straight to the end."""
    stats = planned_stats("03_priority_tie.txt")
    assert stats.total_wait == 0


def test_tie_on_longest_wait_goes_to_lowest_number() -> None:
    """Two drones with the same wait: the first one is reported."""
    hop = Hop(2, Link("s", "e"), "e")
    stats = FleetStats([Route(2, [hop]), Route(1, [hop])])
    longest = stats.longest_wait()
    assert longest is not None and longest.drone == 1


def test_queue_footer() -> None:
    """The footer of the queue names D2 and the restricted tunnel."""
    reader = ChartReader(CUSTOM / "02_restricted_queue.txt")
    space = reader.airspace()
    routes = FleetPlanner(space, reader.fleet_size()).plan()
    assert routes is not None
    timeline = Timeline(routes, space.start.name, space.end.name)
    stats = FleetStats(routes)
    assert stats.busiest(space, timeline) == [("tunnel", 2)]
    assert stats.footer(space, timeline) == [
        "stats: waiting 1 turn in total, 0.5 per drone",
        "stats: longest wait D2, 1 turn",
        "stats: busiest zones: tunnel (2)",
    ]


def test_plural() -> None:
    """Only a count of one keeps the singular."""
    assert FleetStats.plural(1, "turn") == "turn"
    assert [FleetStats.plural(n, "turn") for n in (0, 2)] == ["turns"] * 2


def test_empty_fleet() -> None:
    """No route gives zeros and no longest wait."""
    stats = FleetStats([])
    assert (stats.total_wait, stats.average_wait) == (0, 0.0)
    assert stats.longest_wait() is None
