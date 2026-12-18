"""Write the station network and a chosen route to a standalone HTML map.

The map is an additional output. It only reads the station data and the result
of a search that already ran, so the algorithms, their routes, their costs and
their expanded/generated counts are exactly the same with or without it.

One HTML file is produced: the station and route data are written inline as
JSON, and the page draws them with the Leaflet map library loaded from a public
CDN when the file is opened in a browser. Python therefore still needs nothing
outside the standard library; only the browser needs an internet connection,
and only to fetch the map library and the OpenStreetMap tiles.

Stations carry two coordinate systems. ``x``/``y`` are the abstract layout used
by the search, the Tkinter canvas and the heuristic, and they are never changed
here. ``lat``/``lon`` are a separate display field used only by this module.
"""
import json
from pathlib import Path

LEAFLET_VERSION = "1.9.4"
LEAFLET_CSS = "https://unpkg.com/leaflet@{}/dist/leaflet.css".format(LEAFLET_VERSION)
LEAFLET_JS = "https://unpkg.com/leaflet@{}/dist/leaflet.js".format(LEAFLET_VERSION)
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

DEFAULT_PLACE = "Alamein International University, New Alamein City, Egypt"
DEFAULT_NOTE = (
    "Station positions are illustrative. The campus coordinates are a uniform "
    "projection of the project's abstract x/y layout onto the area around the "
    "university, so the shape of the network matches the graph in the GUI and "
    "the command line. Connection lines are direct links between stations, not "
    "real walking paths."
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def station_position(station_id, station):
    """Return (lat, lon) for one station, or raise ValueError if it has none."""
    try:
        lat = float(station["lat"])
        lon = float(station["lon"])
    except (KeyError, TypeError, ValueError):
        raise ValueError(
            "Station {} has no usable latitude/longitude. Every station needs "
            "'lat' and 'lon' to appear on the map.".format(station_id)
        )
    if not -90.0 <= lat <= 90.0 or not -180.0 <= lon <= 180.0:
        raise ValueError(
            "Station {} has coordinates outside the valid range: {}, {}.".format(
                station_id, lat, lon
            )
        )
    return lat, lon


def build_payload(data, route=None, place=DEFAULT_PLACE, title=None, note=None):
    """Collect the map data: stations, connections and the chosen route."""
    stations = data.get("stations", {})
    payload_stations = []
    for station_id, station in stations.items():
        lat, lon = station_position(station_id, station)
        payload_stations.append({
            "id": station_id,
            "name": station.get("name", station_id),
            "lat": lat,
            "lon": lon,
            "available": bool(station.get("available", False)),
        })

    connections = []
    for edge in data.get("connections", []):
        source = edge.get("from")
        destination = edge.get("to")
        # Self-connections carry no geometry, and unknown stations cannot be drawn.
        if source not in stations or destination not in stations or source == destination:
            continue
        connections.append({
            "from": source,
            "to": destination,
            "cost": edge.get("cost"),
            "open": bool(edge.get("available", True)),
            "one_way": bool(edge.get("one_way", False)),
        })

    route = list(route or [])
    unknown = [station_id for station_id in route if station_id not in stations]
    if unknown:
        raise ValueError(
            "The route refers to unknown station(s): {}.".format(", ".join(unknown))
        )

    return {
        "title": title or "PowerBank route map",
        "place": place,
        "note": note or DEFAULT_NOTE,
        "stations": payload_stations,
        "connections": connections,
        "route": route,
    }


def route_cost(data, route):
    """Sum the connection costs along a route; None when a link is missing."""
    costs = {}
    for edge in data.get("connections", []):
        # accept the raw data ("available") and the map payload ("open")
        if not edge.get("available", edge.get("open", True)):
            continue
        cost = edge.get("cost")
        costs[(edge.get("from"), edge.get("to"))] = cost
        if not edge.get("one_way", False):
            costs[(edge.get("to"), edge.get("from"))] = cost
    total = 0.0
    for source, destination in zip(route, route[1:]):
        if (source, destination) not in costs:
            return None
        total += costs[(source, destination)]
    return total


def _number(value):
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return "{:g}".format(value)
    return str(value)


def _route_text(route, stations):
    if not route:
        return "No route"
    parts = []
    for station_id in route:
        name = stations.get(station_id, {}).get("name", station_id)
        parts.append("{} ({})".format(_escape(name), _escape(station_id)))
    return " &rarr; ".join(parts)


def _search_table(results):
    """HTML rows comparing the algorithms that were run, or an empty string."""
    results = [(name, result) for name, result in results if result]
    if not results:
        return ""
    rows = (
        ("Status", "status", None),
        ("Total cost", "cost", None),
        ("Expanded nodes", "expanded_nodes", None),
        ("Generated nodes", "generated_nodes", None),
        ("Path length (edges)", "path_length", None),
        ("Runtime (ms)", "execution_time_ms", "{:.4f}"),
        ("Heuristic scale", "heuristic_scale", "{:.4f} x distance"),
    )
    head = "".join("<th>{}</th>".format(name) for name, _ in results)
    body = []
    for label, key, pattern in rows:
        cells = []
        for _name, result in results:
            value = result.get(key)
            if value is None:
                text = "N/A"
            elif pattern:
                text = pattern.format(value)
            else:
                text = _number(value)
            cells.append("<td>{}</td>".format(text))
        body.append("<tr><th scope=\"row\">{}</th>{}</tr>".format(label, "".join(cells)))
    return (
        "<h3>Search effort</h3><table class=\"effort\"><thead><tr><th>Metric</th>"
        + head
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table>"
    )


def _facts(payload, results):
    stations = {station["id"]: station for station in payload["stations"]}
    route = payload["route"]
    result = next((result for _name, result in results if result), None)
    if result is not None:
        status = result.get("status", "N/A")
        cost = result.get("cost")
        length = result.get("path_length")
    else:
        status = "Route" if route else "No route"
        cost = route_cost({"connections": payload["connections"]}, route) if route else None
        length = max(0, len(route) - 1)
    rows = (
        ("Status", status),
        ("Total cost", _number(cost)),
        ("Path length (edges)", _number(length)),
        ("Stations on the route", len(route)),
        ("Network", "{} stations, {} connections".format(
            len(payload["stations"]), len(payload["connections"]))),
    )
    return "".join(
        "<div class=\"fact\"><dt>{}</dt><dd>{}</dd></div>".format(label, value)
        for label, value in rows
    ), stations


def render_html(payload, results=None):
    """Render the whole page as one self-contained HTML string."""
    results = list(results or [])
    facts, stations = _facts(payload, results)
    route_line = _route_text(payload["route"], stations)
    data_json = json.dumps(
        {
            "stations": payload["stations"],
            "connections": payload["connections"],
            "route": payload["route"],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    # "</" would end the script block early, so escape every "<" in the data.
    data_json = data_json.replace("<", "\\u003c")

    return _TEMPLATE.format(
        title=_escape(payload["title"]),
        place=_escape(payload["place"]),
        note=_escape(payload["note"]),
        route_line=route_line,
        facts=facts,
        effort=_search_table(results),
        leaflet_css=LEAFLET_CSS,
        leaflet_js=LEAFLET_JS,
        tile_url=TILE_URL,
        data_json=data_json,
    )


def _escape(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def default_output_path(start, goal, root=None):
    """Where the command line and the GUI put a generated map."""
    base = Path(root) if root else PROJECT_ROOT
    return base / "output" / "route_map_{}_{}.html".format(start, goal)


def write_map(data, route, output_path, place=DEFAULT_PLACE, title=None,
              results=None, note=None):
    """Write the HTML map and return its path."""
    payload = build_payload(data, route, place=place, title=title, note=note)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(payload, results=results), encoding="utf-8")
    return path


_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="{leaflet_css}">
<style>
  :root {{
    --ink: #0b1220;
    --panel: #121c2e;
    --panel-light: #18253a;
    --border: #26354b;
    --text: #edf3fb;
    --muted: #9aabc1;
    --accent: #39c6a5;
    --route: #12b886;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; height: 100%; }}
  body {{
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--ink);
    color: var(--text);
    display: flex;
    flex-direction: column;
  }}
  header {{
    padding: 18px 26px 14px;
    border-bottom: 1px solid var(--border);
    background: var(--panel);
  }}
  .brand {{
    font-size: 11px;
    letter-spacing: 0.14em;
    font-weight: 700;
    color: var(--accent);
  }}
  header h1 {{ margin: 6px 0 2px; font-size: 20px; font-weight: 650; }}
  header p {{ margin: 0; font-size: 13px; color: var(--muted); }}
  main {{ flex: 1; display: flex; min-height: 0; }}
  #map {{ flex: 1; min-height: 320px; background: #dfe6ee; }}
  aside {{
    width: 340px;
    flex: none;
    overflow-y: auto;
    padding: 18px 20px 24px;
    border-left: 1px solid var(--border);
    background: var(--panel);
  }}
  aside h2 {{
    margin: 0 0 6px;
    font-size: 11px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
  }}
  aside h3 {{
    margin: 20px 0 8px;
    font-size: 11px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
  }}
  .route {{
    margin: 0 0 4px;
    font-size: 14px;
    line-height: 1.55;
    font-weight: 600;
    color: var(--accent);
  }}
  dl.facts {{ margin: 12px 0 0; }}
  .fact {{ display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; border-bottom: 1px solid #1d2a3d; }}
  .fact dt {{ margin: 0; color: var(--muted); font-size: 12.5px; }}
  .fact dd {{ margin: 0; font-size: 12.5px; font-weight: 600; text-align: right; }}
  table.effort {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  table.effort th, table.effort td {{ padding: 5px 4px; text-align: right; border-bottom: 1px solid #1d2a3d; }}
  table.effort thead th {{ color: var(--muted); font-weight: 600; }}
  table.effort th[scope="row"] {{ text-align: left; color: var(--muted); font-weight: 400; }}
  table.effort td {{ font-weight: 600; font-variant-numeric: tabular-nums; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 10px; font-size: 11.5px; color: var(--muted); }}
  .legend span {{ display: inline-flex; align-items: center; gap: 6px; }}
  .swatch {{ width: 11px; height: 11px; border-radius: 50%; border: 2px solid #364fc7; background: #fff; }}
  .swatch.route {{ border-color: #0b3d2e; background: var(--route); }}
  .swatch.closed {{ border-color: #495057; background: #868e96; }}
  .line-swatch {{ width: 16px; height: 0; border-top: 3px solid var(--route); }}
  .line-swatch.closed {{ border-top: 2px dashed #c2c8d2; }}
  .note {{ margin: 18px 0 0; font-size: 11.5px; line-height: 1.5; color: #8496ad; }}
  .fallback {{
    margin: 24px;
    padding: 16px 18px;
    border: 1px solid #6b4b18;
    border-radius: 8px;
    background: #2a2113;
    color: #ffd8a8;
    font-size: 13px;
  }}
  .stop-badge {{
    background: #0b3d2e;
    color: #e9fff7;
    border: 2px solid var(--route);
    border-radius: 50%;
    width: 18px;
    height: 18px;
    font: 700 10px/14px "Segoe UI", system-ui, sans-serif;
    text-align: center;
  }}
  .leaflet-popup-content {{ font-family: "Segoe UI", system-ui, sans-serif; font-size: 12.5px; }}
  @media (max-width: 780px) {{
    main {{ flex-direction: column; }}
    #map {{ min-height: 55vh; }}
    aside {{ width: auto; border-left: 0; border-top: 1px solid var(--border); }}
  }}
</style>
</head>
<body>
<header>
  <div class="brand">POWERBANK ROUTE FINDER</div>
  <h1>{title}</h1>
  <p>{place}</p>
</header>
<main>
  <div id="map" role="img" aria-label="Map of the station network with the chosen route drawn on it"></div>
  <aside>
    <h2>Chosen route</h2>
    <p class="route">{route_line}</p>
    <dl class="facts">{facts}</dl>
    {effort}
    <h3>Legend</h3>
    <div class="legend">
      <span><i class="line-swatch"></i> chosen route</span>
      <span><i class="swatch route"></i> station on the route</span>
      <span><i class="swatch"></i> other station</span>
      <span><i class="swatch closed"></i> unavailable</span>
      <span><i class="line-swatch closed"></i> closed connection</span>
    </div>
    <p class="note">{note}</p>
  </aside>
</main>
<div id="fallback" class="fallback" hidden>
  The map library could not be loaded. Open this page with an internet
  connection so the map library and the map tiles can be downloaded; the route
  itself is listed in the panel.
</div>
<script id="map-data" type="application/json">{data_json}</script>
<script src="{leaflet_js}"></script>
<script>
(function () {{
  "use strict";
  var data = JSON.parse(document.getElementById("map-data").textContent);
  var mapElement = document.getElementById("map");
  if (typeof L === "undefined") {{
    document.getElementById("fallback").hidden = false;
    mapElement.style.display = "none";
    return;
  }}
  var byId = {{}};
  data.stations.forEach(function (station) {{ byId[station.id] = station; }});
  function latlng(station) {{ return [station.lat, station.lon]; }}
  function escapeHtml(text) {{
    return String(text).replace(/[&<>"']/g, function (character) {{
      return {{"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}}[character];
    }});
  }}

  var map = L.map("map", {{ scrollWheelZoom: true, zoomSnap: 0.5 }});
  L.tileLayer("{tile_url}", {{
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }}).addTo(map);

  data.connections.forEach(function (connection) {{
    var source = byId[connection.from];
    var destination = byId[connection.to];
    if (!source || !destination) {{ return; }}
    L.polyline([latlng(source), latlng(destination)], {{
      color: connection.open ? "#8d9bb0" : "#c2c8d2",
      weight: connection.open ? 2 : 1.5,
      opacity: connection.open ? 0.85 : 0.75,
      dashArray: connection.open ? null : "5 6"
    }})
      .addTo(map)
      .bindTooltip(escapeHtml(connection.from + " to " + connection.to) +
                   " · cost " + connection.cost +
                   (connection.open ? "" : " · closed"));
  }});

  var route = data.route.filter(function (stationId) {{ return byId[stationId]; }});
  if (route.length > 1) {{
    var points = route.map(function (stationId) {{ return latlng(byId[stationId]); }});
    L.polyline(points, {{ color: "#0b3d2e", weight: 13, opacity: 0.22, lineCap: "round" }}).addTo(map);
    L.polyline(points, {{ color: "#12b886", weight: 6, lineCap: "round" }}).addTo(map);
  }}

  var stopOrder = {{}};
  route.forEach(function (stationId, index) {{ stopOrder[stationId] = index + 1; }});

  data.stations.forEach(function (station) {{
    var onRoute = Object.prototype.hasOwnProperty.call(stopOrder, station.id);
    var marker = L.circleMarker(latlng(station), {{
      radius: onRoute ? 11 : 9,
      color: !station.available ? "#495057" : onRoute ? "#0b3d2e" : "#364fc7",
      weight: 2,
      fillColor: !station.available ? "#868e96" : onRoute ? "#12b886" : "#ffffff",
      fillOpacity: 1
    }}).addTo(map);
    var popup = "<b>" + escapeHtml(station.id) + " · " + escapeHtml(station.name) + "</b><br>" +
      station.lat.toFixed(5) + ", " + station.lon.toFixed(5) +
      (onRoute ? "<br>Stop " + stopOrder[station.id] + " on the route" : "") +
      (station.available ? "" : "<br>Unavailable");
    marker.bindPopup(popup);
    marker.bindTooltip(escapeHtml(station.id + " · " + station.name), {{ direction: "top", offset: [0, -8] }});
    if (onRoute) {{
      L.marker(latlng(station), {{
        icon: L.divIcon({{ className: "stop-badge", html: String(stopOrder[station.id]), iconSize: [18, 18] }}),
        interactive: false
      }}).addTo(map);
    }}
  }});

  var bounds = L.latLngBounds(data.stations.map(latlng));
  if (bounds.isValid()) {{
    map.fitBounds(bounds, {{ padding: [44, 44] }});
  }}
}})();
</script>
</body>
</html>
"""
