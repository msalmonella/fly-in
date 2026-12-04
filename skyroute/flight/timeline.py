"""Where every drone is at the end of each turn."""

from dataclasses import dataclass, field

from skyroute.flight.route import Route


@dataclass
class Snapshot:
    """Positions of the fleet at the end of one turn.

    Attributes:
        turn: Turn number, 0 being the start of the simulation.
        zones: Drone names inside each zone that holds at least one,
            delivered drones excluded.
        transit: Drone names flying on each link (by its label) towards
            a restricted zone.
        delivered: Drone names already in the end zone.
    """

    turn: int
    zones: dict[str, list[str]] = field(default_factory=dict)
    transit: dict[str, list[str]] = field(default_factory=dict)
    delivered: list[str] = field(default_factory=list)


class Timeline:
    """Replay planned routes to know the fleet's state at any turn."""

    def __init__(self, routes: list[Route], start: str, end: str) -> None:
        """Remember the routes and the two special zones.

        Args:
            routes: One route per drone.
            start: Name of the start zone.
            end: Name of the end zone.
        """
        self.routes = sorted(routes, key=lambda route: route.drone)
        self.start = start
        self.end = end

    @property
    def turns(self) -> int:
        """Turn at which the last drone lands."""
        return max((route.arrival for route in self.routes), default=0)

    def at(self, turn: int) -> Snapshot:
        """Build the snapshot of the end of ``turn``.

        Args:
            turn: Turn number, 0 for the starting state.
        """
        shot = Snapshot(turn)
        for route in self.routes:
            last = None
            for hop in route.hops:
                if hop.turn > turn:
                    break
                last = hop
            if last is None:
                shot.zones.setdefault(self.start, []).append(route.name)
            elif last.in_transit and last.turn == turn:
                shot.transit.setdefault(last.place, []).append(route.name)
            elif last.zone == self.end:
                shot.delivered.append(route.name)
            else:
                shot.zones.setdefault(last.zone, []).append(route.name)
        return shot
