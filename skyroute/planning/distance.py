"""How many turns separate each zone from the end, on an empty network."""

import heapq

from skyroute.airspace.network import Airspace

Rank = tuple[int, int]


class TurnsToGoal:
    """Fewest turns from every zone to the end zone, nobody else flying.

    The cost of a move is paid on the zone it enters (``entry_turns``:
    2 for a restricted zone, 1 otherwise), so the table is filled with
    a Dijkstra walk that starts at the end and goes backwards. Blocked
    zones can never be entered and get no value.

    Ties are broken towards priority zones: each zone also stores how
    many priority zones the best path enters, and between two paths of
    the same length the one with more of them wins.
    """

    def __init__(self, space: Airspace) -> None:
        """Fill the table for the whole network.

        Args:
            space: The network to measure.
        """
        self.space = space
        self._rank: dict[str, Rank] = self._fill()

    def _fill(self) -> dict[str, Rank]:
        """Run the backward Dijkstra walk from the end zone.

        Returns:
            For every zone that can reach the end, its rank
            ``(turns, -priority_zones)``; smaller is better.
        """
        end = self.space.end
        best: dict[str, Rank] = {end.name: (0, 0)}
        heap: list[tuple[Rank, str]] = [((0, 0), end.name)]
        while heap:
            rank, name = heapq.heappop(heap)
            if rank > best[name]:
                continue
            entered = self.space.zone(name)
            if not entered.kind.accessible:
                continue
            turns, bonus = rank
            step = (turns + entered.kind.entry_turns,
                    bonus - (1 if entered.kind.preferred else 0))
            for _, previous in self.space.exits(name):
                if not previous.kind.accessible:
                    continue
                if previous.name not in best or step < best[previous.name]:
                    best[previous.name] = step
                    heapq.heappush(heap, (step, previous.name))
        return best

    def turns(self, name: str) -> int | None:
        """Fewest turns from ``name`` to the end, ``None`` if impossible.

        Args:
            name: Name of a zone.
        """
        rank = self._rank.get(name)
        return None if rank is None else rank[0]

    def rank(self, name: str) -> Rank | None:
        """Full ``(turns, -priority_zones)`` rank of a zone, if any.

        Args:
            name: Name of a zone.
        """
        return self._rank.get(name)
