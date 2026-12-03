"""A single zone (vertex) of the drone network."""

from dataclasses import dataclass
from enum import Enum

from skyroute.airspace.kinds import ZoneKind

FORBIDDEN_NAME_CHARS = frozenset("- \t")


class ZoneRole(Enum):
    """Role of a zone in the network, given by its line prefix."""

    START = "start_hub"
    END = "end_hub"
    WAYPOINT = "hub"


@dataclass(frozen=True)
class Zone:
    """Immutable description of one zone.

    Attributes:
        name: Unique identifier, without dashes or whitespace.
        x: Horizontal coordinate (only used for display).
        y: Vertical coordinate (only used for display).
        kind: Category deciding access and move cost.
        role: Start, end or ordinary waypoint.
        color: Optional colour name used by the display.
        max_drones: Declared capacity (ignored for start / end).
    """

    name: str
    x: int
    y: int
    kind: ZoneKind = ZoneKind.NORMAL
    role: ZoneRole = ZoneRole.WAYPOINT
    color: str | None = None
    max_drones: int = 1

    def __post_init__(self) -> None:
        """Reject values that can never describe a valid zone.

        Raises:
            ValueError: On an invalid name or a non positive capacity.
        """
        if not self.name:
            raise ValueError("zone name cannot be empty")
        if FORBIDDEN_NAME_CHARS.intersection(self.name):
            raise ValueError(
                f"zone name '{self.name}' cannot contain dashes or spaces"
            )
        if self.max_drones < 1:
            raise ValueError(
                f"max_drones of '{self.name}' must be a positive integer"
            )

    @property
    def is_terminal(self) -> bool:
        """Whether the zone is the start or the end of the network."""
        return self.role is not ZoneRole.WAYPOINT

    @property
    def capacity(self) -> int | None:
        """How many drones may stay here at once, ``None`` if unlimited."""
        if self.is_terminal:
            return None
        return self.max_drones

    def can_hold(self, count: int) -> bool:
        """Tell whether ``count`` drones fit in the zone at the same time.

        Args:
            count: Number of drones that would occupy the zone.

        Returns:
            True when the capacity is not exceeded.
        """
        limit = self.capacity
        return limit is None or count <= limit
