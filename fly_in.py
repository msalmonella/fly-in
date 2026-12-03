"""Entry point of Fly-in: route a drone fleet described by a map file."""

import argparse
import sys
from pathlib import Path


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
    print(f"map: {options.map_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
