"""Numbers about a planned fleet: who had to wait, and for how long."""

from skyroute.flight.route import Route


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
