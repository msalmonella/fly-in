"""Who holds which zone and which link at every turn."""

from collections import Counter

from skyroute.airspace.link import Link
from skyroute.airspace.zone import Zone
from skyroute.flight.route import Route


class Ledger:
    """Space-time reservation table shared by all planned drones.

    Turns are counted from 1; turn 0 is the starting state, with every
    drone in the start zone.

    * A zone booking at turn ``t`` means a drone is inside the zone at
      the end of turn ``t``. A drone leaving during turn ``t`` does not
      book it, so its place is free for another drone in that same
      turn.
    * A link booking at turn ``t`` means a drone starts crossing the
      link during turn ``t``. The second turn of a move into a
      restricted zone books nothing: the link is freed on arrival.
    """

    def __init__(self) -> None:
        """Start with nothing booked."""
        self._zones: Counter[tuple[str, int]] = Counter()
        self._links: Counter[tuple[frozenset[str], int]] = Counter()

    def zone_load(self, name: str, turn: int) -> int:
        """Number of drones booked inside a zone at the end of a turn.

        Args:
            name: Name of the zone.
            turn: Turn number.
        """
        return self._zones[(name, turn)]

    def link_load(self, link: Link, turn: int) -> int:
        """Number of drones that start crossing a link during a turn.

        Args:
            link: The link.
            turn: Turn number.
        """
        return self._links[(link.key, turn)]

    def zone_has_room(self, zone: Zone, turn: int) -> bool:
        """Tell whether one more drone fits in ``zone`` at ``turn``.

        Args:
            zone: The zone to enter or stay in.
            turn: Turn number.
        """
        return zone.can_hold(self.zone_load(zone.name, turn) + 1)

    def link_has_room(self, link: Link, turn: int) -> bool:
        """Tell whether one more drone may start crossing ``link``.

        Args:
            link: The link to use.
            turn: Turn number.
        """
        return self.link_load(link, turn) < link.capacity

    def book_zone(self, name: str, turn: int) -> None:
        """Record a drone inside a zone at the end of a turn.

        Args:
            name: Name of the zone.
            turn: Turn number.
        """
        self._zones[(name, turn)] += 1

    def book_link(self, link: Link, turn: int) -> None:
        """Record a drone starting to cross a link during a turn.

        Args:
            link: The link.
            turn: Turn number.
        """
        self._links[(link.key, turn)] += 1

    def book_route(self, route: Route, origin: str) -> None:
        """Book every zone and link a planned drone will hold.

        Waiting turns book the zone the drone waits in. The arrival
        turn of a restricted move books the zone but not the link.

        Args:
            route: The planned flight.
            origin: Name of the zone the drone starts from.
        """
        where = origin
        last_turn = 0
        landing = False
        for hop in route.hops:
            for waiting in range(last_turn + 1, hop.turn):
                self.book_zone(where, waiting)
            if not landing:
                self.book_link(hop.link, hop.turn)
            landing = hop.in_transit
            if not hop.in_transit:
                where = hop.zone
                self.book_zone(where, hop.turn)
            last_turn = hop.turn
