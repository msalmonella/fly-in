"""Draw the state of the network at the end of a turn."""

from skyroute.airspace.kinds import ZoneKind
from skyroute.airspace.network import Airspace
from skyroute.airspace.zone import Zone
from skyroute.display.palette import Palette
from skyroute.flight.route import Hop
from skyroute.flight.timeline import Snapshot

KIND_TAGS = {
    ZoneKind.NORMAL: " ",
    ZoneKind.PRIORITY: "P",
    ZoneKind.RESTRICTED: "R",
    ZoneKind.BLOCKED: "X",
}
BAR_CELLS = 6


class Board:
    """Text panel showing who is where after a turn.

    Only the start zone, the end zone and the zones holding drones are
    listed, in the order of the map file, so that big maps stay short.
    Each line shows the zone kind, its name in its own colour, a fill
    bar against its capacity and the drones inside.
    """

    def __init__(self, space: Airspace, palette: Palette) -> None:
        """Prepare drawing for one network.

        Args:
            space: The network being simulated.
            palette: Colours to use (possibly disabled).
        """
        self.space = space
        self.palette = palette
        self.width = max(len(zone.name) for zone in space.zones)

    def tint(self, hop: Hop) -> str:
        """Write the place of a move in colour, for the turn lines.

        A zone gets its own map colour; a link crossed towards a
        restricted zone is grey.

        Args:
            hop: The move to write.
        """
        if hop.in_transit:
            return self.palette.paint(hop.place, "gray")
        return self.palette.paint(hop.place, self.space.zone(hop.zone).color)

    def render(self, shot: Snapshot, fleet: int) -> list[str]:
        """Draw one snapshot.

        Args:
            shot: Fleet positions at the end of a turn.
            fleet: Total number of drones.

        Returns:
            The panel, one string per line.
        """
        landed = len(shot.delivered)
        title = f"-- turn {shot.turn} . {landed}/{fleet} delivered --"
        lines = [self.palette.paint(title, "white", bold=True)]
        for zone in self.space.zones:
            drones = shot.zones.get(zone.name, [])
            if zone.name == self.space.end.name:
                drones = shot.delivered
            if drones or zone.is_terminal:
                lines.append(self._zone_line(zone, drones))
        for label, drones in shot.transit.items():
            arrow = self.palette.paint("~>", "gray")
            lines.append(f"    {arrow} {label}: {' '.join(drones)}")
        return lines

    def _zone_line(self, zone: Zone, drones: list[str]) -> str:
        """Draw the line of a single zone.

        Args:
            zone: The zone.
            drones: Names of the drones inside it.
        """
        tag = KIND_TAGS[zone.kind]
        name = self.palette.paint(zone.name.ljust(self.width), zone.color,
                                  bold=bool(drones))
        gauge = self._gauge(zone, len(drones))
        return f"  {tag} {name} {gauge} {' '.join(drones)}".rstrip()

    def _gauge(self, zone: Zone, count: int) -> str:
        """Fill bar and counter, e.g. ``###--- 3/6``.

        Args:
            zone: The zone.
            count: Number of drones inside.
        """
        limit = zone.capacity
        if limit is None:
            return f"{'':{BAR_CELLS}} {count:>2}/inf"
        cells = min(limit, BAR_CELLS)
        full = round(cells * count / limit)
        bar = "#" * full + "-" * (cells - full)
        color = "red" if count >= limit else "green"
        bar = self.palette.paint(bar, color) + " " * (BAR_CELLS - cells)
        return f"{bar} {count:>2}/{limit}"
