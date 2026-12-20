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
make run MAP=maps/medium/03_priority_puzzle.txt ARGS="--visual --check"
make debug            # same as run (MAP and ARGS too), under pdb
make check            # every subject map with --check, stops on the first fault
make lint             # flake8 + mypy with the flags of the subject
make lint-strict      # flake8 + mypy --strict
make test             # pytest suite in tests/
make clean            # remove caches
```

The program can also be called directly:

```sh
python3 fly_in.py [--visual] [--delay SECONDS] [--no-color] [--check] <map file>
```

| option            | effect                                                                   |
|-------------------|--------------------------------------------------------------------------|
| `--visual`        | draw the zones and the drones after every turn                           |
| `--delay SECONDS` | with `--visual`, wait before each turn (0 to 10 s) to watch the replay   |
| `--no-color`      | never write colour codes (they are also off when stdout is not a tty)    |
| `--check`         | replay the plan with the referee and report any broken rule on stderr    |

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

## Example

Input, `maps/easy/02_simple_fork.txt`: four drones, a junction that holds
two of them and two single lanes towards the goal.

```text
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

Expected output of `python3 fly_in.py --check maps/easy/02_simple_fork.txt`:

```text
D1-junction D2-junction
D1-path_a D2-path_b D3-junction D4-junction
D1-goal D2-goal D3-path_a D4-path_b
D3-goal D4-goal
```

and on standard error:

```text
4 drones delivered in 4 turns
referee: 0 faults
```

Two drones enter the junction together (its capacity is 2), then split
over both lanes while the next two take their place; the fleet lands in 4
turns, the optimum.

A drone flying towards a restricted zone is printed on the connection for
the first of its two turns, as in `maps/medium/03_priority_puzzle.txt`:

```text
D1-fast_junction D3-start-slow_path1
D1-fast_path D2-fast_junction D3-slow_path1 D5-start-slow_path1
```

Errors stop the program with status `1` and a message on standard error:

```text
$ python3 fly_in.py maps/invalid/06_dash_in_name.txt
fly_in: error: line 4: zone name 'north-gate' cannot contain dashes or spaces
$ python3 fly_in.py maps/custom/01_cut_off_dock.txt
fly_in: error: no route from pad to dock: the map cannot be solved
```

## Algorithm

### Idea: space-time reservations

Instead of finding paths first and fixing collisions afterwards, every drone
is planned directly in *space and time*. The drones are taken one after the
other: D1 gets the earliest arrival on an empty network, D2 the earliest
arrival that does not break anything D1 booked, and so on. A booked plan is
never changed, so there are no conflicts to repair and no deadlocks: a drone
that cannot move simply waits, and waiting is part of its plan.

### Steps

1. **Reachability** (`planning/reach.py`) – a breadth first walk from the
   start zone that never enters blocked zones. If the end zone is not
   reached the map is reported as unsolvable before any planning.
2. **Turns to goal** (`planning/distance.py`) – a Dijkstra walk that starts
   from the end zone and goes backwards. The cost of a move is paid on the
   zone it enters (2 turns for `restricted`, 1 otherwise), so every zone
   gets the fewest turns it needs to reach the end on an empty network. Each
   zone also keeps how many `priority` zones that best path enters, used to
   break ties.
3. **Ledger** (`planning/ledger.py`) – the shared reservation table. It
   counts, per turn, the drones inside each zone at the end of the turn and
   the drones starting to cross each link. Leaving a zone frees it in the same
   turn (a single-file column advances one step per turn), and the landing
   turn of a restricted move does not use the link, exactly like the D1/D2
   example of the subject.
4. **Search** (`planning/search.py`) – an A* search over `(zone, turn)`
   states. From a state a drone may wait one turn, fly to a neighbour, or start
   a two-turn flight to a restricted zone (it must be sure to find room on
   landing, it can never hover on the link). The cost of a state is its turn,
   the estimate is the turns-to-goal table, and between equal estimates the
   path through more priority zones is tried first. The first time the end
   zone is popped is the earliest possible arrival for that drone.
5. **Fleet** (`planning/fleet.py`) – runs the search for D1, D2, … and books
   each route in the ledger. The search is bounded by a *horizon* (last turn
   a route may use), first guessed as `turns_to_goal + 2 × fleet`. If a drone
   finds nothing the horizon is doubled; it never needs to exceed
   `turns_to_goal × fleet`, the time of flying the drones strictly one after
   the other, so a reachable map always gets a plan.

The plan is then checked by an independent **referee**
(`flight/referee.py`, `--check`) that shares no code with the planner: it
replays every hop and recounts every zone and link.

### Results

| map                         | drones | turns | optimum |
|-----------------------------|-------:|------:|--------:|
| easy/01_linear_path         |      2 |     4 |       4 |
| easy/02_simple_fork         |      4 |     4 |       4 |
| easy/03_basic_capacity      |      4 |     4 |       4 |
| medium/01_dead_end_trap     |      5 |     8 |       8 |
| medium/02_circular_loop     |      6 |    10 |      10 |
| medium/03_priority_puzzle   |      5 |     6 |       6 |
| hard/01_maze_nightmare      |      8 |    13 |      13 |
| hard/02_capacity_hell       |     12 |    16 |      16 |
| hard/03_ultimate_challenge  |     15 |    26 |      26 |
| challenger/01_the_impossible_dream | 25 | 43 |      43 |

Every map reaches its optimum and passes the referee. Planning one of these
maps takes a few milliseconds.

### Complexity, memory and caching

With `Z` zones, `L` links, `N` drones and a horizon of `H` turns:

- the turns-to-goal table costs `O((Z + L) log Z)` and is computed **once**
  and reused by every search (it does not depend on the other drones);
- one search visits at most `Z × H` states, each with at most `degree + 1`
  successors, so it is `O((Z + L) × H × log(Z × H))` in the worst case and
  much less in practice thanks to the A* estimate;
- paths are **not** cached: each drone is searched again, because the free
  room changes after every booking;
- memory is the ledger (`O(N × H)` bookings at most) plus one search at a
  time (`O(Z × H)`).

Since `H` grows with `N`, the whole plan is roughly quadratic in the number
of drones. Measured on `hard/03_ultimate_challenge` with more drones:

| drones | turns | planning time |
|-------:|------:|--------------:|
|    100 |   111 |       ~0.1 s  |
|    500 |   511 |       ~1.8 s  |
|   1000 |  1011 |       ~8.1 s  |

### Limits

Planning the drones one by one is greedy: an early drone never gives way to
a later one, so on some networks the total can be above the optimum (it is
not on the subject maps). Because waiting at the start is always allowed, a
plan is still always found when the end is reachable.

## Visual representation

Everything is drawn in the terminal with 24-bit ANSI colours
(`display/palette.py`).

**Coloured turn lines.** On a terminal every move keeps the subject format
but the place is painted: a zone in the colour given by its `color=` tag, a
link crossed towards a restricted zone in grey. The subject allows any single
word as a colour, so names missing from the palette still get a stable
colour computed from their letters, and `rainbow` paints each letter
differently. The drone names stay plain so that the line is easy to scan.

**The board (`--visual`).** After the starting state and after every turn
line, a small panel shows where the fleet is:

```text
D1-fast_path D2-fast_junction D3-slow_path1 D5-start-slow_path1
-- turn 2 . 0/5 delivered --
    start                 1/inf D4
  R slow_path1    #       1/1 D3
  P fast_junction #-      1/2 D2
  P fast_path     #       1/1 D1
    goal                  0/inf
    ~> start-slow_path1: D5
```

- the title gives the turn and how many drones are already delivered;
- the letter before a zone is its type: `P` priority, `R` restricted,
  `X` blocked, blank for normal;
- the zone name is in its map colour, in bold when drones are inside;
- the gauge shows the occupancy against `max_drones` (`#` taken, `-` free),
  green while there is room and red when the zone is full; start and end
  zones have no limit (`inf`);
- `~>` lines list the drones still flying on a link towards a restricted
  zone.

Only the start, the end and the zones that hold drones are listed, so the
panel stays short on big maps such as the challenger one.

**Watching it move (`--delay`).** `--visual --delay 0.5` waits half a second
before each turn. On a terminal the screen is then cleared before every
frame, so the board stays in place and only the turn lines played so far are
kept above it; it looks like a small animation:

```sh
make run MAP=maps/hard/02_capacity_hell.txt ARGS="--visual --delay 0.5"
```

When the output is piped nothing is cleared, the frames are simply written
one after the other.

**Stats footer.** A `--visual` run ends with a few numbers on standard
error (`flight/stats.py`): how many turns the drones spent waiting, which
drone waited the longest, and the three zones where drones spent the most
turns, which are usually the bottlenecks of the map:

```text
12 drones delivered in 16 turns
stats: waiting 26 turns in total, 2.2 per drone
stats: longest wait D11, 6 turns
stats: busiest zones: priority_bypass2 (19), convergence (17), final_bottleneck (14)
```

**Why it helps.** The turn lines only say who moved. The board shows what the
planner had to deal with: which zones are full (red gauges are the
bottlenecks), where drones wait instead of moving, which drones are halfway
through a two-turn restricted flight, and how fast the fleet drains into the
end zone. Comparing two maps side by side makes it clear why one needs more
turns than the other.

**When colours are off.** With `--no-color`, or when standard output is not
a terminal (a pipe or a file), no escape code is written at all, so the
output can be compared or graded as plain text. The board only uses ASCII
characters, so it works on terminals that are not UTF-8.

## Resources

Graph search:

- E. W. Dijkstra, *A note on two problems in connexion with graphs*,
  Numerische Mathematik 1 (1959) – the shortest path walk behind the
  turns-to-goal table.
- P. E. Hart, N. J. Nilsson, B. Raphael, *A Formal Basis for the Heuristic
  Determination of Minimum Cost Paths*, IEEE Transactions on Systems Science
  and Cybernetics 4(2) (1968) – the A* search and why an estimate that never
  overshoots gives the earliest arrival.
- D. Silver, *Cooperative Pathfinding*, AIIDE 2005 – planning agents one
  after the other in space and time with a shared reservation table, the
  idea behind the ledger.
- Red Blob Games, *Introduction to the A\* Algorithm* –
  <https://www.redblobgames.com/pathfinding/a-star/introduction.html>

Python and the terminal:

- `heapq` – <https://docs.python.org/3/library/heapq.html>
- `dataclasses` – <https://docs.python.org/3/library/dataclasses.html>
- `argparse` – <https://docs.python.org/3/library/argparse.html>
- `collections.Counter` – <https://docs.python.org/3/library/collections.html>
- mypy documentation – <https://mypy.readthedocs.io/>
- ANSI escape codes (24-bit colour) –
  <https://en.wikipedia.org/wiki/ANSI_escape_code>
