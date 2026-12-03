"""A bidirectional connection (edge) between two zones."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Link:
    """Immutable undirected connection between two zone names.

    The order in which the two ends were written in the map file is
    kept, because it is the name printed for drones flying on the
    link, but two links with swapped ends are considered the same.

    Attributes:
        first: Name of the zone written left of the dash.
        second: Name of the zone written right of the dash.
        capacity: How many drones may use the link during one turn.
    """

    first: str
    second: str
    capacity: int = 1

    def __post_init__(self) -> None:
        """Reject self loops and non positive capacities.

        Raises:
            ValueError: If the link is invalid.
        """
        if self.first == self.second:
            raise ValueError(f"zone '{self.first}' cannot link to itself")
        if self.capacity < 1:
            raise ValueError(
                f"max_link_capacity of '{self.label}' must be a positive "
                "integer"
            )

    @property
    def label(self) -> str:
        """Name of the link as written in the map, e.g. ``a-b``."""
        return f"{self.first}-{self.second}"

    @property
    def key(self) -> frozenset[str]:
        """Order independent identity, used to detect duplicates."""
        return frozenset((self.first, self.second))

    def touches(self, zone: str) -> bool:
        """Tell whether ``zone`` is one of the two ends of the link.

        Args:
            zone: Name of a zone.

        Returns:
            True if the link starts or ends at ``zone``.
        """
        return zone in (self.first, self.second)

    def other_end(self, zone: str) -> str:
        """Return the end of the link that is not ``zone``.

        Args:
            zone: Name of one end of the link.

        Returns:
            Name of the opposite end.

        Raises:
            ValueError: If ``zone`` is not an end of the link.
        """
        if zone == self.first:
            return self.second
        if zone == self.second:
            return self.first
        raise ValueError(f"zone '{zone}' is not an end of '{self.label}'")
