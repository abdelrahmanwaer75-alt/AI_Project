# AIE111 – PowerBank Intelligent Route Finder

## Overview
A route-search system that models PowerBank stations as a weighted graph and compares two manually implemented AI search algorithms: Uniform Cost Search (UCS) and A*. It includes a graphical interface and a command-line interface.

## Requirements
- Python 3.8 or newer
- No third-party packages

## Run
Open a terminal in this project folder and run:

```bash
python src/run_gui.py
```

The GUI displays the station network as a graph. Choose start and destination from the lists or click two stations on the graph. It enumerates every loop-free route between them, displays paths using station IDs (for example, `S1 -> S2 -> S6`), identifies the shortest and longest costs, and lists the alternatives in the **All routes** tab. Selecting a route highlights it on the graph. The **Algorithm comparison** tab reports UCS/A* status, path cost, expanded and generated nodes, path length, and runtime.

To use the command-line interface instead, run:

```bash
python src/main.py
```

Choose a menu option. Station IDs are S1 through S8. S8 is intentionally unavailable; S7 is disconnected for no-route testing.

## Run automated tests
```bash
python tests/test_cases.py
```

The automated suite covers three normal route queries with both UCS and A*,
the disconnected station, an unknown station ID, an unavailable station,
a same-station query, and shortest/longest simple-route summaries.

## Project files
- `src/algorithms/`: UCS, A*, and heuristic modules
- `src/core/`: graph and JSON loading, validation, route analysis, path helpers, and performance metrics
- `src/gui/`: Tkinter graphical interface, kept separate from the search algorithms and core logic
- `src/interfaces/cli.py`: command-line application
- `src/run_gui.py`, `src/main.py`: application entry points
- `data/stations.json`: sample station network
- `tests/test_cases.py`: automated Phase 2 test suite
- `tests/test_results.txt`: latest saved test run
- `PHASE2_REPORT.docx`: Phase 2 implementation and verification report

All Python source code is grouped under `src/`. The `gui` folder contains only the graphical interface; `algorithms` and `core` hold the search algorithms and shared project logic. The project uses Python's standard library only, including Tkinter for the GUI.

## Graph and costs
Each connection has a numeric travel cost. A connection is two-way unless `one_way` is true. Connections marked `available: false` are omitted from the usable graph. Station availability is checked before a search is launched from either interface.

## Heuristic safety
Euclidean distance is used only when every included edge cost is at least the straight-line distance between its endpoints. Otherwise A* automatically uses `h(n)=0`, preserving optimality while behaving like UCS. This avoids an overestimating heuristic.

## Metrics
- Expanded nodes: nodes removed from the priority queue and actually expanded (the goal is counted when popped).
- Generated nodes: start plus successful best-cost insertions into the frontier.
- Path length: number of edges in the returned route.
- Execution time: measured with `time.perf_counter()` and reported in milliseconds.

Small execution-time differences are noisy and can change between runs. Expanded-node counts are usually more informative on this small example.
