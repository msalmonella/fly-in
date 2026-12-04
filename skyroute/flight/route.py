"""The planned flight of one drone, turn by turn."""

from dataclasses import dataclass, field

from skyroute.airspace.link import Link


@dataclass(frozen=True)
class Hop:
    """One move of a drone, made during a single turn.

    Waiting turns are not stored: a drone that has no hop at a turn
    simply stays where it is.

    Attributes:
        turn: Turn during which the move happens (from 1).
        link: Link the drone flies on.
        zone: Zone the move leads to.
        in_transit: True on the first turn of a move into a restricted
            zone, when the drone ends the turn on the link itself.
    """

    turn: int
    link: Link
    zone: str
    in_transit: bool = False

    @property
    def place(self) -> str:
        """Where the drone is at the end of the turn, as printed."""
        return self.link.label if self.in_transit else self.zone


@dataclass
class Route:
    """All the hops of one drone, from the start zone to the end zone.

    Attributes:
        drone: Drone number, starting at 1.
        hops: Moves in turn order.
    """

    drone: int
    hops: list[Hop] = field(default_factory=list)

    @property
    def name(self) -> str:
        """Drone identifier as printed, e.g. ``D3``."""
        return f"D{self.drone}"

    @property
    def arrival(self) -> int:
        """Turn of the last hop, 0 when the drone never moved."""
        return self.hops[-1].turn if self.hops else 0

    def hop_at(self, turn: int) -> Hop | None:
        """Return the move made during ``turn``, if any.

        Args:
            turn: Turn number.
        """
        for hop in self.hops:
            if hop.turn == turn:
                return hop
        return None
