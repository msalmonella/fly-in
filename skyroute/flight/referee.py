"""Check planned routes against the rules of the subject."""

from skyroute.airspace.kinds import ZoneKind
from skyroute.airspace.network import Airspace
from skyroute.flight.route import Hop, Route


class Referee:
    """Replay every route and report each broken rule.

    The referee shares no code with the planner on purpose: it only
    reads the network and the hops, so a bug in the planner cannot
    hide itself here. It first checks how each drone moves on its own,
    then replays the whole fleet to count drones per zone and per
    link at every turn.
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
        faults.extend(self._crowding(routes))
        return faults

    def _crowding(self, routes: list[Route]) -> list[str]:
        """Count drones per zone and per link at every turn.

        A drone counts in a zone at the end of each turn it spends
        there, waiting turns included; leaving during a turn frees the
        place for that same turn. A drone counts on a link on the turn
        it starts crossing it, not on the turn it lands in a
        restricted zone.

        Args:
            routes: One route per drone.

        Returns:
            Messages for every over-crowded zone or link.
        """
        inside: dict[tuple[str, int], list[str]] = {}
        crossing: dict[tuple[frozenset[str], int], list[str]] = {}
        for route in routes:
            where = self.space.start.name
            last_turn = 0
            landing = False
            for hop in route.hops:
                for turn in range(last_turn + 1, hop.turn):
                    inside.setdefault((where, turn), []).append(route.name)
                if not landing:
                    crossing.setdefault((hop.link.key, hop.turn),
                                        []).append(route.name)
                landing = hop.in_transit
                if not hop.in_transit:
                    where = hop.zone
                    inside.setdefault((where, hop.turn),
                                      []).append(route.name)
                last_turn = hop.turn
        faults: list[tuple[int, str]] = []
        for (name, turn), drones in inside.items():
            zone = self.space.zone(name)
            if not zone.can_hold(len(drones)):
                faults.append((turn, f"turn {turn}: zone {name} holds "
                                     f"{len(drones)} drones (max "
                                     f"{zone.capacity}): "
                                     f"{' '.join(drones)}"))
        for (key, turn), drones in crossing.items():
            link = self.space.link_between(*sorted(key))
            if link is not None and len(drones) > link.capacity:
                faults.append((turn, f"turn {turn}: link {link.label} "
                                     f"carries {len(drones)} drones (max "
                                     f"{link.capacity}): "
                                     f"{' '.join(drones)}"))
        return [message for _, message in sorted(faults)]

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
