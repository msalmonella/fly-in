"""The ``[key=value ...]`` metadata block at the end of a map line."""

from .errors import ChartError


class Tags:
    """Metadata of one zone or connection line.

    The block is checked as soon as it is read: it must be the last
    thing on the line, hold ``key=value`` tokens only, repeat no key and
    use only the keys allowed for that kind of line.
    """

    def __init__(self, line_no: int, tail: str | None,
                 allowed: frozenset[str], owner: str) -> None:
        """Read and check a metadata block.

        Args:
            line_no: Line number, used in error messages.
            tail: Text after the opening ``[``, e.g. ``"color=red]"``,
                or None when the line has no block.
            allowed: Keys accepted on this kind of line.
            owner: What the line describes (``zone`` or ``connection``),
                used in error messages.

        Raises:
            ChartError: If the block is not closed at the end of the
                line, a tag is not ``key=value``, a key repeats or is
                not allowed.
        """
        self.line_no = line_no
        self._values: dict[str, str] = {}
        if tail is not None:
            self._read(tail)
        unknown = sorted(set(self._values) - allowed)
        if unknown:
            raise ChartError(line_no, f"unknown {owner} tag '{unknown[0]}'")

    def _read(self, tail: str) -> None:
        """Split the block into its ``key=value`` pairs."""
        if not tail.endswith("]") or "[" in tail or "]" in tail[:-1]:
            raise ChartError(self.line_no, "metadata must be a single "
                                           "'[...]' block at the end of "
                                           "the line")
        for token in tail[:-1].split():
            key, sep, value = token.partition("=")
            if not sep or not key or not value:
                raise ChartError(self.line_no,
                                 f"metadata tag '{token}' must be key=value")
            if key in self._values:
                raise ChartError(self.line_no,
                                 f"metadata tag '{key}' is repeated")
            self._values[key] = value

    def text(self, key: str, default: str | None = None) -> str | None:
        """Return the value of ``key`` as written.

        Args:
            key: Tag name.
            default: Value when the tag is absent.
        """
        return self._values.get(key, default)

    def number(self, key: str, default: int) -> int:
        """Return the value of ``key`` as an integer.

        Args:
            key: Tag name.
            default: Value when the tag is absent.

        Raises:
            ChartError: If the value is not an integer. Its sign is
                checked later by the zone or link that receives it.
        """
        if key not in self._values:
            return default
        try:
            return int(self._values[key])
        except ValueError:
            raise ChartError(self.line_no,
                             f"{key} must be a positive integer") from None
