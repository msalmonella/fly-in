"""Check planned routes against the rules of the subject."""

from skyroute.airspace.kinds import ZoneKind
from skyroute.airspace.network import Airspace
from skyroute.flight.route import Hop, Route


class Referee:
    """Replay every route and report each broken rule.

    The referee shares no code with the planner on purpose: it only
    reads the network and the hops, so a bug in the planner cannot
    hide itself here. For now it checks how each drone moves on its
    own; capacities are checked separately.
    """

    def __init__(self, space: Airspace) -> None:
        """Referee flights through ``space``.

        Args:
            space: The network the routes fly through.
        """
        self.space = space

    def review(self, routes: list[Route]) -> list[str]:
        """Check every route.

        Args:
            routes: One route per drone.

        Returns:
            A message per broken rule; empty when everything is legal.
        """
        faults: list[str] = []
        for route in routes:
            faults.extend(self._follow(route))
        return faults

    def _follow(self, route: Route) -> list[str]:
        """Walk one drone's hops from the start zone.

        Args:
            route: The route to check.

        Returns:
            Messages for this drone's broken rules.
        """
        faults: list[str] = []
        where = self.space.start.name
        last_turn = 0
        pending: Hop | None = None
        for hop in route.hops:
            said = f"turn {hop.turn}: {route.name}"
            if hop.turn <= last_turn:
                faults.append(f"{said} moves twice in a turn or back "
                              "in time")
            last_turn = hop.turn
            if pending is not None:
                lands = (hop.turn == pending.turn + 1
                         and hop.link == pending.link
                         and not hop.in_transit)
                if not lands:
                    faults.append(f"{said} stays on {pending.place} instead "
                                  "of landing")
                pending = None
                where = hop.zone
                continue
            if where == self.space.end.name:
                faults.append(f"{said} moves after being delivered")
            linked = (hop.link.touches(where)
                      and hop.link.other_end(where) == hop.zone
                      and self.space.link_between(where, hop.zone)
                      is not None)
            if not linked:
                faults.append(f"{said} jumps from {where} to {hop.zone} "
                              "without a connection")
            kind = self.space.zone(hop.zone).kind
            if kind is ZoneKind.BLOCKED:
                faults.append(f"{said} enters blocked zone {hop.zone}")
            needs_transit = kind.accessible and kind.entry_turns > 1
            if needs_transit != hop.in_transit:
                faults.append(f"{said} reaches {hop.zone} in the wrong "
                              "number of turns")
            if hop.in_transit:
                pending = hop
            else:
                where = hop.zone
        if pending is not None:
            faults.append(f"{route.name} never lands from {pending.place}")
        elif where != self.space.end.name:
            faults.append(f"{route.name} is never delivered (stops in "
                          f"{where})")
        return faults
