"""Entry point of Fly-in: route a drone fleet described by a map file."""

import argparse
import sys
from pathlib import Path

from skyroute.charts.errors import ChartError
from skyroute.charts.reader import ChartReader
from skyroute.display.board import Board
from skyroute.display.palette import Palette
from skyroute.flight.log import TurnLog
from skyroute.flight.timeline import Timeline
from skyroute.planning.fleet import FleetPlanner
from skyroute.planning.reach import ReachMap


class CommandLine:
    """Parse and hold the options given on the command line.

    Attributes:
        map_path: Path of the map file to load.
        visual: Draw the board of the network after every turn.
        color: Use ANSI colours (off for ``--no-color`` or when the
            output is not a terminal).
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
        parser.add_argument("--visual", action="store_true",
                            help="draw the zones and drones after each turn")
        parser.add_argument("--no-color", action="store_true",
                            help="never use terminal colours")
        args = parser.parse_args(argv)
        self.map_path: Path = args.map
        self.visual: bool = args.visual
        self.color: bool = not args.no_color and sys.stdout.isatty()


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
    board = Board(space, Palette(options.color)) if options.visual else None
    timeline = Timeline(routes, space.start.name, space.end.name)
    if board is not None:
        print("\n".join(board.render(timeline.at(0), fleet)))
    for turn, line in enumerate(log.lines(), start=1):
        print(line)
        if board is not None:
            print("\n".join(board.render(timeline.at(turn), fleet)))
    print(f"{fleet} drones delivered in {log.turns} turns",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
