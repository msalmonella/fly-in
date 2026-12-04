"""Turn a map file into an airspace."""

from pathlib import Path


class ChartReader:
    """Read a map file line by line.

    For now it only keeps the meaningful lines: blank lines and
    comments (everything after a ``#``) are dropped.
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
