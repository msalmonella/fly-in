"""Entry point of Fly-in: route a drone fleet described by a map file."""

import argparse
import sys
from pathlib import Path

from skyroute.charts.errors import ChartError
from skyroute.charts.reader import ChartReader
from skyroute.flight.log import TurnLog
from skyroute.planning.fleet import FleetPlanner
from skyroute.planning.reach import ReachMap


class CommandLine:
    """Parse and hold the options given on the command line.

    Attributes:
        map_path: Path of the map file to load.
    """

    def __init__(self, argv: list[str]) -> None:
        """Parse ``argv`` (without the program name).

        Args:
            argv: Raw command line arguments.
        """
        parser = argparse.ArgumentParser(
            prog="fly_in",
            description="Route a drone fleet through a zone network "
                        "in as few turns as possible.",
        )
        parser.add_argument("map", type=Path, help="path to a map file")
        args = parser.parse_args(argv)
        self.map_path: Path = args.map


def main(argv: list[str] | None = None) -> int:
    """Run the program and return its exit status.

    Args:
        argv: Arguments to use instead of ``sys.argv[1:]``.

    Returns:
        0 on success, 1 on any user facing error.
    """
    options = CommandLine(sys.argv[1:] if argv is None else argv)
    if not options.map_path.is_file():
        print(f"fly_in: error: map file not found: {options.map_path}",
              file=sys.stderr)
        return 1
    reader = ChartReader(options.map_path)
    try:
        fleet = reader.fleet_size()
        space = reader.airspace()
    except ChartError as exc:
        print(f"fly_in: error: {exc}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print(f"fly_in: error: cannot read {options.map_path}: {exc}",
              file=sys.stderr)
        return 1
    if not ReachMap(space).end_reachable:
        print(f"fly_in: error: no route from {space.start.name} to "
              f"{space.end.name}: the map cannot be solved",
              file=sys.stderr)
        return 1
    routes = FleetPlanner(space, fleet).plan()
    if routes is None:
        print("fly_in: error: no plan found for the whole fleet",
              file=sys.stderr)
        return 1
    log = TurnLog(routes)
    for line in log.lines():
        print(line)
    print(f"{fleet} drones delivered in {log.turns} turns",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
