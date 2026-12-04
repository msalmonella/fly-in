"""Turn planned routes into the turn by turn output of the subject."""

from collections.abc import Callable

from skyroute.flight.route import Hop, Route

Tint = Callable[[Hop], str]


class TurnLog:
    """One line per simulation turn, listing the moves made in it.

    A move is written ``D<id>-<zone>``, or ``D<id>-<link>`` while the
    drone is still flying towards a restricted zone. Drones that do
    not move during a turn are left out of its line.
    """

    def __init__(self, routes: list[Route], tint: Tint | None = None) -> None:
        """Remember the routes to print.

        Args:
            routes: One route per drone.
            tint: Optional function writing the place of a hop, used to
                colour it; the plain place name when omitted.
        """
        self.routes = sorted(routes, key=lambda route: route.drone)
        self.tint = tint

    @property
    def turns(self) -> int:
        """Number of turns until the last drone lands."""
        return max((route.arrival for route in self.routes), default=0)

    def moves_at(self, turn: int) -> list[str]:
        """Every move made during ``turn``, in drone order.

        Args:
            turn: Turn number, from 1.
        """
        moves: list[str] = []
        for route in self.routes:
            hop = route.hop_at(turn)
            if hop is not None:
                place = hop.place if self.tint is None else self.tint(hop)
                moves.append(f"{route.name}-{place}")
        return moves

    def lines(self) -> list[str]:
        """The whole output, one string per turn."""
        return [" ".join(self.moves_at(turn))
                for turn in range(1, self.turns + 1)]
