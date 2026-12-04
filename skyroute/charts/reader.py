"""Turn a map file into an airspace."""

from pathlib import Path

from skyroute.airspace.kinds import ZoneKind
from skyroute.airspace.link import Link
from skyroute.airspace.network import Airspace
from skyroute.airspace.zone import Zone, ZoneRole

from .errors import ChartError

ZONE_PREFIXES = {role.value: role for role in ZoneRole}
ZONE_TAGS = frozenset({"zone", "color", "max_drones"})
LINK_PREFIX = "connection"
LINK_TAGS = frozenset({"max_link_capacity"})


class ChartReader:
    """Read a map file line by line.

    Blank lines and comments (everything after a ``#``) are dropped.
    For now the drone count, the zone lines and the connection lines
    (with their ``[...]`` metadata) are understood, each on its own.
    """

    def __init__(self, path: Path) -> None:
        """Remember which file to read.

        Args:
            path: Location of the map file.
        """
        self.path = path

    def meaningful_lines(self) -> list[tuple[int, str]]:
        """Return the non empty lines of the file with their number.

        Returns:
            ``(line_no, text)`` pairs, ``line_no`` starting at 1 and
            ``text`` stripped of comments and surrounding whitespace.
        """
        kept: list[tuple[int, str]] = []
        with self.path.open(encoding="utf-8") as handle:
            for line_no, raw in enumerate(handle, start=1):
                text = raw.split("#", 1)[0].strip()
                if text:
                    kept.append((line_no, text))
        return kept

    def fleet_size(self) -> int:
        """Read the number of drones from the first meaningful line.

        Returns:
            The drone count, always at least 1.

        Raises:
            ChartError: If the file is empty, does not start with
                ``nb_drones: <count>`` or the count is not a positive
                integer.
        """
        lines = self.meaningful_lines()
        if not lines:
            raise ChartError(1, "map file is empty")
        line_no, text = lines[0]
        key, sep, value = text.partition(":")
        if not sep or key.strip() != "nb_drones":
            raise ChartError(line_no,
                             "first line must be 'nb_drones: <count>'")
        try:
            count = int(value.strip())
        except ValueError:
            raise ChartError(
                line_no, f"drone count is not a number: {value.strip()!r}"
            ) from None
        if count < 1:
            raise ChartError(line_no, "drone count must be positive")
        return count

    def zones(self) -> list[Zone]:
        """Build a zone for every ``start_hub``, ``hub`` or ``end_hub``.

        Lines with any other prefix are skipped for now.

        Returns:
            The zones in the order they appear in the file.

        Raises:
            ChartError: If a zone line is malformed.
        """
        found: list[Zone] = []
        for line_no, text in self.meaningful_lines()[1:]:
            prefix, sep, rest = text.partition(":")
            role = ZONE_PREFIXES.get(prefix.strip())
            if sep and role is not None:
                found.append(self._zone_from(line_no, role, rest))
        return found

    def links(self) -> list[Link]:
        """Build a link for every ``connection`` line.

        The zones named by a link are not checked here.

        Returns:
            The links in the order they appear in the file.

        Raises:
            ChartError: If a connection line is malformed.
        """
        found: list[Link] = []
        for line_no, text in self.meaningful_lines()[1:]:
            prefix, sep, rest = text.partition(":")
            if sep and prefix.strip() == LINK_PREFIX:
                found.append(self._link_from(line_no, rest))
        return found

    def airspace(self) -> Airspace:
        """Build the whole zone network, in the order of the file.

        Zones and links are added as they are met, so a connection can
        only use zones defined on an earlier line.

        Returns:
            The network with every zone and link of the file.

        Raises:
            ChartError: On a malformed or unknown line, a duplicate
                zone or link, a link to an unknown zone, or a missing /
                repeated start or end zone.
        """
        lines = self.meaningful_lines()
        space = Airspace()
        for line_no, text in lines[1:]:
            prefix, sep, rest = text.partition(":")
            keyword = prefix.strip()
            if not sep:
                raise ChartError(line_no, "line must start with "
                                          "'<keyword>:'")
            if keyword == "nb_drones":
                raise ChartError(line_no, "nb_drones can only be given "
                                          "on the first line")
            role = ZONE_PREFIXES.get(keyword)
            if role is None and keyword != LINK_PREFIX:
                raise ChartError(line_no, f"unknown keyword '{keyword}'")
            try:
                if role is not None:
                    space.add_zone(self._zone_from(line_no, role, rest))
                else:
                    space.add_link(self._link_from(line_no, rest))
            except ValueError as exc:
                raise ChartError(line_no, str(exc)) from None
        last_line = lines[-1][0] if lines else 1
        try:
            space.start
            space.end
        except ValueError as exc:
            raise ChartError(last_line, str(exc)) from None
        return space

    @staticmethod
    def _link_from(line_no: int, rest: str) -> Link:
        """Turn the part after ``connection:`` into a link.

        Args:
            line_no: Line number, used in error messages.
            rest: Text after the colon, e.g. ``"a-b [max_link_capacity=2]"``.

        Returns:
            The new link.

        Raises:
            ChartError: If the ends are not ``<zone1>-<zone2>``, the
                metadata is wrong or the link refuses its values.
        """
        body, bracket, tail = rest.partition("[")
        fields = body.split()
        if len(fields) != 1 or fields[0].count("-") != 1:
            raise ChartError(line_no, "connection line must be "
                                      "'<zone1>-<zone2> [metadata]'")
        first, second = fields[0].split("-")
        if not first or not second:
            raise ChartError(line_no, f"connection '{fields[0]}' misses "
                                      "a zone name")
        tags = ChartReader._tags_from(line_no, tail) if bracket else {}
        unknown = sorted(set(tags) - LINK_TAGS)
        if unknown:
            raise ChartError(line_no,
                             f"unknown connection tag '{unknown[0]}'")
        capacity = 1
        if "max_link_capacity" in tags:
            try:
                capacity = int(tags["max_link_capacity"])
            except ValueError:
                raise ChartError(
                    line_no, "max_link_capacity must be a positive integer"
                ) from None
        try:
            return Link(first, second, capacity)
        except ValueError as exc:
            raise ChartError(line_no, str(exc)) from None

    @staticmethod
    def _zone_from(line_no: int, role: ZoneRole, rest: str) -> Zone:
        """Turn the part after ``<prefix>:`` into a zone.

        Args:
            line_no: Line number, used in error messages.
            role: Role given by the line prefix.
            rest: Text after the colon, e.g. ``"hub_a 1 2 [color=red]"``.

        Returns:
            The new zone.

        Raises:
            ChartError: On a wrong field count, bad coordinates, bad
                metadata or a name the zone refuses.
        """
        body, bracket, tail = rest.partition("[")
        fields = body.split()
        if len(fields) != 3:
            raise ChartError(line_no, "zone line must be "
                                      "'<name> <x> <y> [metadata]'")
        name, raw_x, raw_y = fields
        try:
            x, y = int(raw_x), int(raw_y)
        except ValueError:
            raise ChartError(
                line_no, f"coordinates of '{name}' must be integers"
            ) from None
        tags = ChartReader._tags_from(line_no, tail) if bracket else {}
        unknown = sorted(set(tags) - ZONE_TAGS)
        if unknown:
            raise ChartError(line_no, f"unknown zone tag '{unknown[0]}'")
        try:
            kind = ZoneKind.from_label(tags.get("zone", "normal"))
        except ValueError as exc:
            raise ChartError(line_no, str(exc)) from None
        max_drones = 1
        if role is ZoneRole.WAYPOINT and "max_drones" in tags:
            try:
                max_drones = int(tags["max_drones"])
            except ValueError:
                raise ChartError(
                    line_no, "max_drones must be a positive integer"
                ) from None
        try:
            return Zone(name, x, y, kind=kind, role=role,
                        color=tags.get("color"), max_drones=max_drones)
        except ValueError as exc:
            raise ChartError(line_no, str(exc)) from None

    @staticmethod
    def _tags_from(line_no: int, tail: str) -> dict[str, str]:
        """Split a metadata block into ``key=value`` pairs.

        Args:
            line_no: Line number, used in error messages.
            tail: Text after the opening ``[``, e.g. ``"color=red]"``.

        Returns:
            The tags, keyed by name.

        Raises:
            ChartError: If the block is not closed at the end of the
                line, a tag is not ``key=value`` or a key repeats.
        """
        if not tail.endswith("]") or "[" in tail or "]" in tail[:-1]:
            raise ChartError(line_no, "metadata must be a single "
                                      "'[...]' block at the end of the line")
        tags: dict[str, str] = {}
        for token in tail[:-1].split():
            key, sep, value = token.partition("=")
            if not sep or not key or not value:
                raise ChartError(
                    line_no, f"metadata tag '{token}' must be key=value"
                )
            if key in tags:
                raise ChartError(line_no, f"metadata tag '{key}' is repeated")
            tags[key] = value
        return tags
