# AIE111 – PowerBank Intelligent Route Finder

Course project for AIE111 Artificial Intelligence (Alamein International University).
Team Maps.

## Overview
A route-search system that models PowerBank charging stations as a weighted graph and
compares two manually implemented AI search algorithms: Uniform Cost Search (UCS) and A*.
It includes a graphical interface and a command-line interface, and it reports the search
effort of both algorithms so their behaviour can be compared. Both interfaces can also write
the chosen route to a single HTML page that draws the stations and the route on a real map.

## Requirements
- Python 3.8 or newer
- No third-party packages (standard library only, Tkinter for the GUI)
- The generated map page loads the Leaflet map library and the OpenStreetMap tiles from the
  internet when you open it, so viewing a map needs a connection. The Python code still needs
  nothing outside the standard library.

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
the comparison on every ordered pair of available stations and prints the results table;
option 8 writes the chosen route to an HTML map.

### Route map

The map is an additional output next to the GUI and the CLI. The program computes the route
exactly as before and then writes one HTML file that draws every station and connection on a
real map, highlights the chosen route with numbered stops, and lists the route, its cost and
the UCS/A* search effort beside the map.

```bash
python src/run_map.py --start S1 --goal S6
```

The file is written to `output/route_map_S1_S6.html`; open it in any browser. In the
command-line menu the same thing is option 8, and in the GUI it is the **Open route map
(HTML)** button under the route controls, which writes the file and opens it in the default
browser. `--algorithm ucs` or `--algorithm astar` reports a single search; the default,
`compare`, runs both and shows both in the page.

### Interactive street map of Alamein

The static route map above draws the station network. The interactive map is the
other output: a real street map of New Alamein City and the university area,
where you put a start point and an end point anywhere and the route is drawn
along the actual streets.

Open `map/index.html` in a browser (it also works straight from disk). Click once
to set the start, click again to set the end, and the route appears on the
streets. Switch between **By car** and **Walking**: the car route uses the
drivable network and respects one-way streets, the walking route also uses
footpaths, steps and pedestrian areas and ignores one-way restrictions, so the
two routes can differ. Bridges are part of both networks and are counted in the
result. The PowerBank stations S1-S8 are one click away as start or end points.

The shortest route is drawn as a solid line and two other routes, found on the
same street network, are drawn dashed next to it, each with its distance and
time. Click one of the options in the panel, or one of the dashed lines, to make
that route the chosen one.

On Windows, double-click `run_map.bat` instead of opening the file by hand. It
starts a small local server for this folder with Python 3, waits until that
server really answers, opens the map in Google Chrome (or in the default browser,
saying so, when Chrome is not installed), and stops the server again when its
window is closed. If port 8000 is already used it takes the next free port, and
if the map is already running it just opens it. `run_map.bat -Port 8010` picks a
port yourself.

The streets come from OpenStreetMap (Overpass API) and are stored in
`map/network.js`, which the page loads with a `<script>` tag. To rebuild or
refresh that data:

```bash
python src/run_street_map.py             # rebuild from the cached download
python src/run_street_map.py --download  # download the streets again
```

`src/core/street_network.py` holds the download and the graph building; the page
itself is `map/index.html`, `map/app.js` (the controls) and `map/router.js` (the
routing over the street graph, plain JavaScript with no libraries). The map
library is Leaflet, loaded from a CDN, and the tiles come from OpenStreetMap, so
the page needs an internet connection. Streets (c) OpenStreetMap contributors,
Open Database License.

## Run automated tests
```bash
python tests/test_cases.py
```

22 automated checks. They cover three normal route queries with both UCS and A*, the
disconnected station, an unknown station ID, an unavailable station, a same-station query,
shortest/longest simple-route summaries, invalid edge costs and connections, repeated states
in a cyclic graph, heuristic admissibility, the UCS/A* comparison over all station pairs, and
five checks for the map output: the payload covers every station and the chosen route, the
rendered page contains every station and the route, writing a map leaves the data and the
`x`/`y` coordinates untouched, a station without coordinates is rejected, and station names
are escaped in the page. The latest run is saved in `tests/test_results.txt`.

## Run the comparison experiment
```bash
python src/run_experiments.py
```

Runs UCS and A* on all 42 ordered pairs of available stations, prints the table and saves it
to `tests/experiment_results.txt`.

## Project files
- `src/algorithms/`: UCS, A*, and heuristic modules
- `src/core/`: graph and JSON loading, validation, route analysis, path helpers, performance
  metrics, the experiment that compares both algorithms, and the HTML map writer
- `src/core/map_export.py`: writes the standalone HTML map (station and route data inline,
  Leaflet loaded from a CDN when the page is opened)
- `src/gui/`: Tkinter graphical interface, kept separate from the search algorithms and core logic
- `src/interfaces/cli.py`: command-line application
- `src/run_gui.py`, `src/main.py`, `src/run_experiments.py`, `src/run_map.py`: entry points
- `data/stations.json`: sample station network
- `tests/test_cases.py`: automated test suite
- `tests/test_results.txt`: latest saved test run
- `tests/experiment_results.txt`: latest UCS/A* comparison table
- `Phase/`: the submitted Phase 1 proposal, Phase 2 report and Phase 3 final report (the
  earlier ones describe the flat file layout used before the source was grouped under `src/`)

All Python source code is grouped under `src/`. The `gui` folder contains only the graphical
interface; `algorithms` and `core` hold the search algorithms and shared project logic.

## Map coordinates and place

The network is placed on the campus of **Alamein International University in New Alamein
City, Egypt** (about 30.8145 N, 28.9294 E), the university this course belongs to. Each
station therefore carries two coordinate pairs in `data/stations.json`:

- `x`, `y`: the abstract layout used by the search, the Tkinter canvas and the heuristic.
- `lat`, `lon`: a display field read only by the map page.

The latitude and longitude are **illustrative**. They are a uniform projection of the
abstract `x`/`y` layout onto the campus area (0.0004 degrees per unit, roughly 40 to 45 m), so the
shape of the network on the map is the same shape the GUI draws and the algorithms search.
They are not surveyed positions, and the lines on the map are direct links between stations,
not real walking paths. Nothing in the search reads `lat`/`lon`: the heuristic still uses
`x`/`y`, so the routes, the costs, the expanded counts and the saved experiment output are
identical with or without the map.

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
