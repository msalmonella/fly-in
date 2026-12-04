"""The whole zone network: zones, links and who touches whom."""

from collections.abc import Iterator

from skyroute.airspace.link import Link
from skyroute.airspace.zone import Zone, ZoneRole


class Airspace:
    """Undirected graph of zones connected by links.

    Zones must be added before the links that use them. The class only
    guards the structure of the graph (unique names, single start and
    end, no duplicate or dangling links); deciding whether a fleet can
    actually cross it is the planner's job.
    """

    def __init__(self) -> None:
        """Create an empty network."""
        self._zones: dict[str, Zone] = {}
        self._links: dict[frozenset[str], Link] = {}
        self._adjacency: dict[str, list[Link]] = {}
        self._start: Zone | None = None
        self._end: Zone | None = None

    def add_zone(self, zone: Zone) -> None:
        """Register a new zone.

        Args:
            zone: The zone to add.

        Raises:
            ValueError: On a duplicate name or a second start / end.
        """
        if zone.name in self._zones:
            raise ValueError(f"zone '{zone.name}' is defined twice")
        if zone.role is ZoneRole.START:
            if self._start is not None:
                raise ValueError("more than one start_hub is defined")
            self._start = zone
        elif zone.role is ZoneRole.END:
            if self._end is not None:
                raise ValueError("more than one end_hub is defined")
            self._end = zone
        self._zones[zone.name] = zone
        self._adjacency[zone.name] = []

    def add_link(self, link: Link) -> None:
        """Register a new link between two known zones.

        Args:
            link: The link to add.

        Raises:
            ValueError: On an unknown end or an already existing link.
        """
        for end in (link.first, link.second):
            if end not in self._zones:
                raise ValueError(
                    f"link '{link.label}' uses undefined zone '{end}'"
                )
        if link.key in self._links:
            known = self._links[link.key].label
            raise ValueError(
                f"link '{link.label}' duplicates '{known}'"
            )
        self._links[link.key] = link
        self._adjacency[link.first].append(link)
        self._adjacency[link.second].append(link)

    @property
    def start(self) -> Zone:
        """The unique start zone.

        Raises:
            ValueError: If no start_hub was added.
        """
        if self._start is None:
            raise ValueError("no start_hub is defined")
        return self._start

    @property
    def end(self) -> Zone:
        """The unique end zone.

        Raises:
            ValueError: If no end_hub was added.
        """
        if self._end is None:
            raise ValueError("no end_hub is defined")
        return self._end

    @property
    def zones(self) -> tuple[Zone, ...]:
        """All zones, in insertion order."""
        return tuple(self._zones.values())

    @property
    def links(self) -> tuple[Link, ...]:
        """All links, in insertion order."""
        return tuple(self._links.values())

    def zone(self, name: str) -> Zone:
        """Return the zone called ``name``.

        Raises:
            KeyError: If no such zone exists.
        """
        return self._zones[name]

    def link_between(self, first: str, second: str) -> Link | None:
        """Return the link joining two zones, if there is one."""
        return self._links.get(frozenset((first, second)))

    def exits(self, name: str) -> Iterator[tuple[Link, Zone]]:
        """Yield every ``(link, neighbour)`` pair reachable from a zone.

        Blocked neighbours are still yielded: filtering them is left
        to the caller so that the display can draw them.

        Args:
            name: Name of the zone to leave.
        """
        for link in self._adjacency[name]:
            yield link, self._zones[link.other_end(name)]

    def __contains__(self, name: object) -> bool:
        """Tell whether a zone with this name exists."""
        return name in self._zones

    def __len__(self) -> int:
        """Return the number of zones."""
        return len(self._zones)
