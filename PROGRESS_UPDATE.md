# Development Progress Update

## Phase 1 – Proposal (submitted)
- Defined the route-search problem, states, actions, goal and path cost.
- Chose UCS and A* and explained why.
- Wrote the proposal with flowchart, development plan, example results and limits.

## Phase 2 – Implementation (submitted)
- Created sample PowerBank station data in JSON.
- Built an adjacency-list graph with two-way, one-way, closed and disconnected connection support.
- Implemented Uniform Cost Search and A* manually with `heapq`.
- Added route reconstruction, input validation, performance metrics and the interactive menu.
- Added an interactive station graph with click-to-select endpoints, loop-free route enumeration,
  shortest/longest summaries, a route list and UCS/A* comparison metrics.
- Added the automated test suite and saved its results.
- Organized all Python source under `src/`; the graphical interface is isolated in `src/gui/`.

## Phase 3 – Testing, comparison and report
- Fixed the heuristic so the algorithm comparison is meaningful. A* previously fell back to
  `h(n)=0` whenever the raw Euclidean distance could overestimate, which made it behave exactly
  like UCS. The estimate is now scaled by the largest admissible factor
  (`k = 0.7809` on this network) instead of being switched off, so A* stays optimal and the
  comparison measures something.
- Added the comparison experiment over all 42 ordered station pairs and saved the table in
  `tests/experiment_results.txt`: UCS 162 expanded nodes vs A* 125 (22.8% fewer), identical
  optimal costs, A* never worse on any pair.
- Added a table option to the command-line menu (option 7) and a heuristic-scale row to the GUI
  comparison tab.
- Extended the test suite from 8 to 17 checks: invalid and negative edge costs, connections to
  unknown stations, repeated states on a cyclic graph, heuristic admissibility for every pair,
  and the UCS/A* comparison.
- Removed the committed `__pycache__` folders and added `.gitignore`.
- Updated the README (run instructions, heuristic explanation, file map) and wrote the Phase 3 report.

## Verification
Commands:
```
python tests/test_cases.py
python src/run_experiments.py
```

Latest results: **17/17 tests passed** (`tests/test_results.txt`) and the comparison table saved in
`tests/experiment_results.txt`.

## Remaining / Optional
- Run a live classroom demonstration using the GUI or the command-line menu.
- Capture fresh GUI screenshots for the presentation.
