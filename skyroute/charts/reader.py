"""Turn a map file into an airspace."""

from pathlib import Path

from .errors import ChartError


class ChartReader:
    """Read a map file line by line.

    Blank lines and comments (everything after a ``#``) are dropped.
    For now only the drone count of the first line is understood.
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
