"""Which zones a drone can reach at all, ignoring time and capacity."""

from collections import deque

from skyroute.airspace.network import Airspace


class ReachMap:
    """Zones reachable from the start zone, found with a breadth first walk.

    Blocked zones are never entered, so they stop the walk. Capacities
    and move costs do not matter here: the only question is whether a
    path exists, which tells a solvable map from a hopeless one before
    any planning starts.
    """

    def __init__(self, space: Airspace) -> None:
        """Walk the network once from its start zone.

        Args:
            space: The network to explore.
        """
        self.space = space
        self.reached: set[str] = self._walk(space.start.name)

    def _walk(self, origin: str) -> set[str]:
        """Collect every zone reachable from ``origin``.

        Args:
            origin: Name of the zone the walk starts from.

        Returns:
            Names of the reachable zones, ``origin`` included.
        """
        seen = {origin}
        queue = deque([origin])
        while queue:
            current = queue.popleft()
            for _, neighbour in self.space.exits(current):
                if neighbour.name in seen or not neighbour.kind.accessible:
                    continue
                seen.add(neighbour.name)
                queue.append(neighbour.name)
        return seen

    @property
    def end_reachable(self) -> bool:
        """Whether at least one path leads from the start to the end."""
        return self.space.end.name in self.reached
