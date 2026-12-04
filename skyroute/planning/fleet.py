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
        """Last turn any route may use.

        Each drone after the first should not need more than a couple
        of extra turns, so the bound grows with the fleet size.
        """
        first = self.goal.turns(self.space.start.name) or 0
        return first + 2 * self.fleet

    def plan(self) -> list[Route] | None:
        """Plan every drone.

        Returns:
            One route per drone, in drone order, or ``None`` when a
            drone found no route inside the horizon.
        """
        ledger = Ledger()
        search = FlightSearch(self.space, ledger, self.goal, self.horizon())
        routes: list[Route] = []
        for drone in range(1, self.fleet + 1):
            route = search.find(drone)
            if route is None:
                return None
            ledger.book_route(route, self.space.start.name)
            routes.append(route)
        return routes
