"""Zone categories and the rules attached to each of them."""

from enum import Enum


class ZoneKind(Enum):
    """Category of a zone, read from the ``zone=`` metadata tag.

    The category decides whether a drone may enter the zone and how
    many turns the move into it takes.
    """

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    @classmethod
    def from_label(cls, label: str) -> "ZoneKind":
        """Return the kind matching a metadata label.

        Args:
            label: Text found after ``zone=`` in a map file.

        Returns:
            The matching zone kind.

        Raises:
            ValueError: If the label names no known kind.
        """
        for kind in cls:
            if kind.value == label:
                return kind
        allowed = ", ".join(kind.value for kind in cls)
        raise ValueError(
            f"unknown zone type '{label}' (expected one of: {allowed})"
        )

    @property
    def accessible(self) -> bool:
        """Whether a drone is allowed to enter a zone of this kind."""
        return self is not ZoneKind.BLOCKED

    @property
    def preferred(self) -> bool:
        """Whether routes through this kind should win ties."""
        return self is ZoneKind.PRIORITY

    @property
    def entry_turns(self) -> int:
        """Number of turns a move *into* a zone of this kind lasts.

        Raises:
            ValueError: If the zone kind cannot be entered at all.
        """
        if not self.accessible:
            raise ValueError("a blocked zone can never be entered")
        if self is ZoneKind.RESTRICTED:
            return 2
        return 1

    @property
    def tag(self) -> str:
        """One letter shown before the zone on the visual board.

        ``P`` priority, ``R`` restricted, ``X`` blocked and a blank for
        normal zones, so that the usual case stays quiet.
        """
        if self is ZoneKind.PRIORITY:
            return "P"
        if self is ZoneKind.RESTRICTED:
            return "R"
        if self is ZoneKind.BLOCKED:
            return "X"
        return " "
