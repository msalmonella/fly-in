"""Numbers about a planned fleet: who had to wait, and for how long."""

from skyroute.airspace.network import Airspace
from skyroute.flight.route import Route
from skyroute.flight.timeline import Timeline


class FleetStats:
    """Waiting figures of a plan.

    A drone waits on every turn before its landing in which it does not
    move, at the start or in a zone, because the way ahead is full. Both
    turns of a flight into a restricted zone are moves, not waits.
    """

    def __init__(self, routes: list[Route]) -> None:
        """Remember the routes to measure.

        Args:
            routes: One route per drone.
        """
        self.routes = sorted(routes, key=lambda route: route.drone)

    @staticmethod
    def waiting(route: Route) -> int:
        """Turns a drone spent without moving before it landed.

        Args:
            route: The route of the drone.
        """
        return route.arrival - len(route.hops)

    @property
    def total_wait(self) -> int:
        """Waiting turns of the whole fleet."""
        return sum(self.waiting(route) for route in self.routes)

    @property
    def average_wait(self) -> float:
        """Waiting turns per drone."""
        if not self.routes:
            return 0.0
        return self.total_wait / len(self.routes)

    def longest_wait(self) -> Route | None:
        """The drone that waited the most, the lowest number on a tie."""
        return max(self.routes, key=self.waiting, default=None)

    @staticmethod
    def busiest(space: Airspace, timeline: Timeline,
                count: int = 3) -> list[tuple[str, int]]:
        """Zones where drones spent the most turns, start and end aside.

        Args:
            space: The network that was flown.
            timeline: Replay of the same routes.
            count: How many zones to keep.

        Returns:
            ``(zone, drone turns)`` pairs, busiest first, ties in map
            order.
        """
        loads = {zone.name: 0 for zone in space.zones
                 if not zone.is_terminal}
        for turn in range(1, timeline.turns + 1):
            for zone, drones in timeline.at(turn).zones.items():
                if zone in loads:
                    loads[zone] += len(drones)
        ranked = sorted(loads.items(), key=lambda pair: -pair[1])
        return [pair for pair in ranked[:count] if pair[1] > 0]

    def footer(self, space: Airspace, timeline: Timeline) -> list[str]:
        """Short report printed at the end of a visual run.

        Args:
            space: The network that was flown.
            timeline: Replay of the same routes.

        Returns:
            The report, one string per line.
        """
        total = self.total_wait
        lines = [f"stats: waiting {total} {self.plural(total, 'turn')} "
                 f"in total, {self.average_wait:.1f} per drone"]
        longest = self.longest_wait()
        if longest is not None and self.waiting(longest) > 0:
            most = self.waiting(longest)
            lines.append(f"stats: longest wait {longest.name}, "
                         f"{most} {self.plural(most, 'turn')}")
        busy = ", ".join(f"{name} ({load})"
                         for name, load in self.busiest(space, timeline))
        lines.append(f"stats: busiest zones: {busy or 'none'}")
        return lines

    @staticmethod
    def plural(count: int, word: str) -> str:
        """Return ``word`` with an ``s`` unless ``count`` is one.

        Args:
            count: How many there are.
            word: Singular form.
        """
        return word if count == 1 else f"{word}s"
