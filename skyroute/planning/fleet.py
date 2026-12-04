"""Plan the whole fleet, one drone after the other."""

from skyroute.airspace.network import Airspace
from skyroute.flight.route import Route
from skyroute.planning.distance import TurnsToGoal
from skyroute.planning.ledger import Ledger
from skyroute.planning.search import FlightSearch


class FleetPlanner:
    """Give every drone a route that respects the others' bookings.

    Drones are planned in order: D1 takes the earliest arrival on the
    empty network, D2 the earliest arrival around D1, and so on. Each
    route is booked in a shared ledger before the next search starts,
    so no later drone can break an earlier one's plan.
    """

    def __init__(self, space: Airspace, fleet: int) -> None:
        """Prepare the planning of ``fleet`` drones.

        Args:
            space: The network to fly through.
            fleet: Number of drones, at least 1.
        """
        self.space = space
        self.fleet = fleet
        self.goal = TurnsToGoal(space)

    def horizon(self) -> int:
        """First guess of the last turn any route may use.

        Each drone after the first should not need more than a couple
        of extra turns, so the bound grows with the fleet size.
        """
        first = self.goal.turns(self.space.start.name) or 0
        return first + 2 * self.fleet

    def safe_horizon(self) -> int:
        """A horizon that can never be too short.

        Flying the drones strictly one after the other, each on the
        empty network, always works; it needs ``fleet`` times the turns
        of a single flight.
        """
        first = self.goal.turns(self.space.start.name) or 0
        return max(self.horizon(), first * self.fleet)

    def plan(self) -> list[Route] | None:
        """Plan every drone, widening the horizon while it is too short.

        Returns:
            One route per drone, in drone order, or ``None`` when even
            the safe horizon is not enough (the end is unreachable).
        """
        horizon = self.horizon()
        while True:
            routes = self._plan_within(horizon)
            if routes is not None or horizon >= self.safe_horizon():
                return routes
            horizon = min(horizon * 2, self.safe_horizon())

    def _plan_within(self, horizon: int) -> list[Route] | None:
        """Plan every drone with a fixed horizon.

        Args:
            horizon: Last turn any route may use.

        Returns:
            One route per drone, or ``None`` when one drone found no
            route inside the horizon.
        """
        ledger = Ledger()
        search = FlightSearch(self.space, ledger, self.goal, horizon)
        routes: list[Route] = []
        for drone in range(1, self.fleet + 1):
            route = search.find(drone)
            if route is None:
                return None
            ledger.book_route(route, self.space.start.name)
            routes.append(route)
        return routes
