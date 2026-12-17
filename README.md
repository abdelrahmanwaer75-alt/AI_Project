# AIE111 – PowerBank Intelligent Route Finder

Course project for AIE111 Artificial Intelligence (Alamein International University).
Team Maps.

## Overview
A route-search system that models PowerBank charging stations as a weighted graph and
compares two manually implemented AI search algorithms: Uniform Cost Search (UCS) and A*.
It includes a graphical interface and a command-line interface, and it reports the search
effort of both algorithms so their behaviour can be compared.

## Requirements
- Python 3.8 or newer
- No third-party packages (standard library only, Tkinter for the GUI)

## Run
Open a terminal in this project folder and run:

```bash
python src/run_gui.py
```

The GUI displays the station network as a graph. Choose start and destination from the lists
or click two stations on the graph. It enumerates every loop-free route between them, displays
paths using station IDs (for example, `S1 -> S2 -> S6`), identifies the shortest and longest
costs, and lists the alternatives in the **All routes** tab. Selecting a route highlights it on
the graph. The **Algorithm comparison** tab reports UCS/A* status, path cost, expanded and
generated nodes, path length, runtime and the heuristic scale A* used.

To use the command-line interface instead, run:

```bash
python src/main.py
```

Choose a menu option. Station IDs are S1 through S8. S8 is intentionally unavailable; S7 is
disconnected for no-route testing. Option 5 compares UCS and A* for one pair; option 7 runs
the comparison on every ordered pair of available stations and prints the results table.

## Run automated tests
```bash
python tests/test_cases.py
```

17 automated checks. They cover three normal route queries with both UCS and A*, the
disconnected station, an unknown station ID, an unavailable station, a same-station query,
shortest/longest simple-route summaries, invalid edge costs and connections, repeated states
in a cyclic graph, heuristic admissibility, and the UCS/A* comparison over all station pairs.
The latest run is saved in `tests/test_results.txt`.

## Run the comparison experiment
```bash
python src/run_experiments.py
```

Runs UCS and A* on all 42 ordered pairs of available stations, prints the table and saves it
to `tests/experiment_results.txt`.

## Project files
- `src/algorithms/`: UCS, A*, and heuristic modules
- `src/core/`: graph and JSON loading, validation, route analysis, path helpers, performance
  metrics, and the experiment that compares both algorithms
- `src/gui/`: Tkinter graphical interface, kept separate from the search algorithms and core logic
- `src/interfaces/cli.py`: command-line application
- `src/run_gui.py`, `src/main.py`, `src/run_experiments.py`: entry points
- `data/stations.json`: sample station network
- `tests/test_cases.py`: automated test suite
- `tests/test_results.txt`: latest saved test run
- `tests/experiment_results.txt`: latest UCS/A* comparison table
- `Phase/`: the submitted Phase 1 proposal and Phase 2 report (they describe the earlier flat
  file layout, before the source was grouped under `src/`)

All Python source code is grouped under `src/`. The `gui` folder contains only the graphical
interface; `algorithms` and `core` hold the search algorithms and shared project logic.

## Graph and costs
Each connection has a numeric travel cost. A connection is two-way unless `one_way` is true.
Connections marked `available: false` are omitted from the usable graph. Station availability
is checked before a search is launched from either interface.

## Heuristic
A* uses the straight-line (Euclidean) distance to the destination. On this sample network a few
connection costs are smaller than the straight line between their endpoints, so the raw distance
would overestimate the remaining cost and A* could return a sub-optimal route.

The heuristic is therefore scaled by the largest factor `k` that keeps it admissible:

```
h(n) = k * euclidean(n, goal)      k = smallest (cost / distance) over all open connections
```

Because `k * distance(u, v) <= cost(u, v)` for every connection, and by the triangle inequality,
`h(n)` never exceeds the cheapest remaining cost. A* stays optimal and still uses the geometry
to guide the search: on the 42 station pairs it expands 125 nodes instead of the 162 UCS needs,
with the same optimal costs. The scale used is reported in the results (`heuristic_scale`).
The previous version switched the heuristic off (`h(n)=0`) whenever it was unsafe, which made
A* behave exactly like UCS and left nothing to compare.

## Metrics
- Expanded nodes: nodes removed from the priority queue and actually expanded (the goal is counted when popped).
- Generated nodes: start plus successful best-cost insertions into the frontier.
- Path length: number of edges in the returned route.
- Execution time: measured with `time.perf_counter()` and reported in milliseconds.

Small execution-time differences are noisy and can change between runs. Expanded-node counts are
usually more informative on this small example.
