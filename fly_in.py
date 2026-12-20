"""Entry point of Fly-in: route a drone fleet described by a map file."""

import argparse
import os
import sys
import time
from pathlib import Path

from skyroute.charts.errors import ChartError
from skyroute.charts.reader import ChartReader
from skyroute.display.board import Board
from skyroute.display.palette import Palette
from skyroute.flight.log import TurnLog
from skyroute.flight.referee import Referee
from skyroute.flight.stats import FleetStats
from skyroute.flight.timeline import Timeline
from skyroute.planning.fleet import FleetPlanner
from skyroute.planning.reach import ReachMap

# Move the cursor home and clear the terminal.
CLEAR_SCREEN = "\033[H\033[2J"


class CommandLine:
    """Parse and hold the options given on the command line.

    Attributes:
        map_path: Path of the map file to load.
        visual: Draw the board of the network after every turn.
        color: Use ANSI colours (off for ``--no-color`` or when the
            output is not a terminal).
        check: Let the referee replay the plan and report broken rules.
        delay: Seconds to wait before each turn of the visual replay.
        redraw: Clear the terminal before each frame of a slowed visual
            replay, so the board stays in place (only on a terminal).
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
        parser.add_argument("--check", action="store_true",
                            help="replay the plan with the rule referee")
        parser.add_argument("--delay", type=float, default=0.0,
                            metavar="SECONDS",
                            help="with --visual, pause after each turn")
        args = parser.parse_args(argv)
        if not 0 <= args.delay <= 10:
            parser.error("--delay must be between 0 and 10 seconds")
        self.map_path: Path = args.map
        self.visual: bool = args.visual
        self.color: bool = not args.no_color and sys.stdout.isatty()
        self.check: bool = args.check
        self.delay: float = args.delay
        self.redraw: bool = (self.visual and self.delay > 0
                             and sys.stdout.isatty())


class FlyIn:
    """The whole program: load a map, plan the fleet, print the turns."""

    def __init__(self, argv: list[str]) -> None:
        """Read the command line.

        Args:
            argv: Raw command line arguments, without the program name.
        """
        self.options = CommandLine(argv)

    def run(self) -> int:
        """Run the program and return its exit status.

        Returns:
            0 on success, 1 on any user facing error or, with
            ``--check``, when the referee finds a broken rule.
        """
        options = self.options
        if not options.map_path.exists():
            print(f"fly_in: error: map file not found: {options.map_path}",
                  file=sys.stderr)
            return 1
        if not options.map_path.is_file():
            print(f"fly_in: error: not a file: {options.map_path}",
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
        board = Board(space, Palette(options.color))
        log = TurnLog(routes, board.tint)
        timeline = Timeline(routes, space.start.name, space.end.name)
        self.replay(log.lines(), board, timeline, fleet)
        stats = FleetStats(routes)
        drones = stats.plural(fleet, "drone")
        turns = stats.plural(log.turns, "turn")
        print(f"{fleet} {drones} delivered in {log.turns} {turns}",
              file=sys.stderr)
        if options.visual:
            for line in stats.footer(space, timeline):
                print(line, file=sys.stderr)
        if options.check:
            faults = Referee(space).review(routes)
            for fault in faults:
                print(f"referee: {fault}", file=sys.stderr)
            print(f"referee: {len(faults)} faults", file=sys.stderr)
            if faults:
                return 1
        return 0

    def replay(self, lines: list[str], board: Board, timeline: Timeline,
               fleet: int) -> None:
        """Print the turn lines, each followed by the board with --visual.

        Args:
            lines: Turn lines of the plan.
            board: Panel drawer of the network.
            timeline: Fleet positions after every turn.
            fleet: Total number of drones.
        """
        options = self.options
        if not options.visual:
            for line in lines:
                print(line)
            return
        for turn in range(len(lines) + 1):
            if turn and options.delay > 0:
                sys.stdout.flush()
                time.sleep(options.delay)
            if options.redraw:
                print(CLEAR_SCREEN, end="")
                shown = lines[:turn]
            else:
                shown = lines[turn - 1:turn]
            frame = shown + board.render(timeline.at(turn), fleet)
            print("\n".join(frame))


if __name__ == "__main__":
    try:
        status = FlyIn(sys.argv[1:]).run()
        # Flush here, inside the try: a pipe closed early fails on it.
        sys.stdout.flush()
    except KeyboardInterrupt:
        print("\nfly_in: interrupted", file=sys.stderr)
        sys.exit(130)
    except BrokenPipeError:
        # The reader went away (e.g. `| head`): stop quietly, and point
        # stdout at /dev/null so the final flush cannot fail again.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
    sys.exit(status)
