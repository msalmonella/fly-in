"""Turn a map file into an airspace."""

from pathlib import Path

from skyroute.airspace.zone import Zone, ZoneRole

from .errors import ChartError

ZONE_PREFIXES = {role.value: role for role in ZoneRole}


class ChartReader:
    """Read a map file line by line.

    Blank lines and comments (everything after a ``#``) are dropped.
    For now the drone count and the zone lines are understood; the
    ``[...]`` metadata of a zone is still ignored.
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
            ChartError: On a wrong field count, bad coordinates or a
                name the zone refuses.
        """
        fields = rest.partition("[")[0].split()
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
        try:
            return Zone(name, x, y, role=role)
        except ValueError as exc:
            raise ChartError(line_no, str(exc)) from None
