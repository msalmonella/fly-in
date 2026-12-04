"""Space-time A* search: the fastest free flight for a single drone."""

import heapq
from itertools import count

from skyroute.airspace.network import Airspace
from skyroute.flight.route import Hop, Route
from skyroute.planning.distance import TurnsToGoal
from skyroute.planning.ledger import Ledger

State = tuple[str, int]
Step = tuple[State, tuple[Hop, ...], int]


class FlightSearch:
    """Find one drone's route around the bookings of the drones before it.

    A search state is ``(zone, turn)``: the drone is inside ``zone`` at
    the end of ``turn``. From a state the drone may wait one turn or
    fly to a neighbour, as long as the ledger still has room for it.
    Every state costs its turn number, so the first time the end zone
    is popped the drone has its earliest possible arrival. The
    ``TurnsToGoal`` table is the A* estimate of the turns still needed;
    between equal estimates the route entering more priority zones is
    tried first.
    """

    def __init__(self, space: Airspace, ledger: Ledger,
                 goal: TurnsToGoal, horizon: int) -> None:
        """Prepare a search over ``space``.

        Args:
            space: The network to fly through.
            ledger: Bookings of the drones already planned.
            goal: Turns-to-goal estimate for every zone.
            horizon: Last turn a route may use; the search gives up
                beyond it.
        """
        self.space = space
        self.ledger = ledger
        self.goal = goal
        self.horizon = horizon

    def find(self, drone: int) -> Route | None:
        """Search the earliest arrival for one drone.

        The ledger is not changed; book the result yourself.

        Args:
            drone: Number of the drone, stored in the route.

        Returns:
            The route, or ``None`` if no route fits in the horizon.
        """
        origin: State = (self.space.start.name, 0)
        if self.goal.rank(origin[0]) is None:
            return None
        tie = count()
        heap: list[tuple[tuple[int, int, int], int, State]] = [
            ((0, 0, 0), next(tie), origin)
        ]
        bonus: dict[State, int] = {origin: 0}
        parents: dict[State, tuple[State, tuple[Hop, ...]]] = {}
        closed: set[State] = set()
        while heap:
            _, _, state = heapq.heappop(heap)
            if state in closed:
                continue
            closed.add(state)
            if state[0] == self.space.end.name:
                return self._unwind(drone, state, parents)
            for after, hops, gained in self._steps(state):
                rank = self.goal.rank(after[0])
                if after in closed or rank is None:
                    continue
                turn = after[1]
                if turn + rank[0] > self.horizon:
                    continue
                score = bonus[state] - gained
                if after in bonus and bonus[after] <= score:
                    continue
                bonus[after] = score
                parents[after] = (state, hops)
                key = (turn + rank[0], score + rank[1], -turn)
                heapq.heappush(heap, (key, next(tie), after))
        return None

    def _steps(self, state: State) -> list[Step]:
        """List every legal next state, with the hops that lead to it.

        Args:
            state: Current ``(zone, turn)``.

        Returns:
            ``(next_state, hops, priority_gained)`` triples.
        """
        name, turn = state
        here = self.space.zone(name)
        steps: list[Step] = []
        if self.ledger.zone_has_room(here, turn + 1):
            steps.append(((name, turn + 1), (), 0))
        for link, there in self.space.exits(name):
            if not there.kind.accessible:
                continue
            if not self.ledger.link_has_room(link, turn + 1):
                continue
            lands = turn + there.kind.entry_turns
            if not self.ledger.zone_has_room(there, lands):
                continue
            hops = tuple(
                Hop(flying, link, there.name, in_transit=flying < lands)
                for flying in range(turn + 1, lands + 1)
            )
            gained = 1 if there.kind.preferred else 0
            steps.append(((there.name, lands), hops, gained))
        return steps

    @staticmethod
    def _unwind(drone: int, state: State,
                parents: dict[State, tuple[State, tuple[Hop, ...]]]
                ) -> Route:
        """Rebuild the route that led to ``state``.

        Args:
            drone: Number of the drone.
            state: The final state, inside the end zone.
            parents: How each state was reached.

        Returns:
            The route, hops in turn order.
        """
        pieces: list[tuple[Hop, ...]] = []
        while state in parents:
            state, hops = parents[state]
            pieces.append(hops)
        route = Route(drone)
        for hops in reversed(pieces):
            route.hops.extend(hops)
        return route
