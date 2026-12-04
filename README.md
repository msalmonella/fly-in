*This project has been created as part of the 42 curriculum by cbozkurt.*

# fly-in

Drones are interesting.

## Description

Fly-in routes a fleet of drones from a start zone to an end zone through a
network of connected zones, in as few simulation turns as possible.

The network is read from a map file. Zones can be `normal`, `priority`
(preferred), `restricted` (entering takes two turns) or `blocked` (never
entered); zones and connections have capacities that must hold at every turn.
The program plans one route per drone, prints the moves turn by turn in the
format required by the subject, and can draw the state of the network after
each turn with colours taken from the map.

The code is a small Python package, `skyroute`, with no runtime dependency:

| package             | role                                                           |
|---------------------|----------------------------------------------------------------|
| `skyroute.charts`   | map file reader and its error messages (with line numbers)     |
| `skyroute.airspace` | zones, links and the network graph                             |
| `skyroute.planning` | reachability, turns-to-goal table, reservation ledger, search  |
| `skyroute.flight`   | routes, turn output, timeline replay and the rule referee      |
| `skyroute.display`  | colour palette and the per-turn board                          |

`fly_in.py` is the entry point that ties them together.

## Instructions

Python 3.10 or later is required. Everything below runs from the repository
root.

```sh
make install          # create .venv and install the dev tools (flake8, mypy, pytest)
make run              # run the default map (maps/easy/01_linear_path.txt)
make run MAP=maps/hard/02_capacity_hell.txt
make debug            # same as run, under pdb
make lint             # flake8 + mypy with the flags of the subject
make lint-strict      # flake8 + mypy --strict
make test             # pytest suite in tests/
make clean            # remove caches
```

The program can also be called directly:

```sh
python3 fly_in.py [--visual] [--no-color] [--check] <map file>
```

| option       | effect                                                                   |
|--------------|--------------------------------------------------------------------------|
| `--visual`   | draw the zones and the drones after every turn                           |
| `--no-color` | never write colour codes (they are also off when stdout is not a tty)    |
| `--check`    | replay the plan with the referee and report any broken rule on stderr    |

Standard output only ever holds the turn lines of the subject
(`D1-roof D2-gate ...`); the summary (`5 drones delivered in 6 turns`) and
every message go to standard error. The exit status is `0` on success and
`1` on a parse error, an unreadable file, a map with no route from start to
end, or (with `--check`) a broken rule.

Extra maps live next to the subject ones:

- `maps/invalid/` – one parse error per file, the expected message is on its
  first line;
- `maps/custom/` – valid maps used to test edge cases (e.g. an unreachable
  end zone).
