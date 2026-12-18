"""Download the OpenStreetMap street network of Alamein and build the map data.

This module feeds the interactive street map (``map/index.html``). It downloads
every road in and around New Alamein City from the OpenStreetMap Overpass API,
keeps the streets that cars and pedestrians can actually use, and writes them as
one JavaScript data file the page loads with a plain ``<script>`` tag. That way
the page also works when it is opened straight from disk, with no server.

Nothing here touches the station graph, the GUI or the command line: the street
network is a separate data set used only by the map page. Python still needs
nothing outside the standard library; only the download needs the internet, and
the download is cached so it happens once.

Data copyright: OpenStreetMap contributors, Open Database License (ODbL).
"""
import base64
import gzip
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# New Alamein City and the university area, with room around both.
# (south, west, north, east)
DEFAULT_BBOX = (30.76, 28.84, 30.96, 29.06)

# Overpass mirrors are tried in order; a mirror that fails is skipped.
OVERPASS_ENDPOINTS = (
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
TILE_SIZE = 0.05
USER_AGENT = "AI_Project-alamein-map/1.0 (student course project)"

RAW_PATH = PROJECT_ROOT / "data" / "osm_alamein_raw.json"
NETWORK_PATH = PROJECT_ROOT / "map" / "network.js"

# Streets a car can drive on.
CAR_KINDS = frozenset((
    "motorway", "motorway_link",
    "trunk", "trunk_link",
    "primary", "primary_link",
    "secondary", "secondary_link",
    "tertiary", "tertiary_link",
    "unclassified", "residential", "living_street", "service", "road",
))

# Streets a pedestrian can walk on. Motorways are excluded: there is no footway.
FOOT_KINDS = frozenset((
    "trunk", "trunk_link",
    "primary", "primary_link",
    "secondary", "secondary_link",
    "tertiary", "tertiary_link",
    "unclassified", "residential", "living_street", "service", "road",
    "footway", "pedestrian", "path", "steps", "track", "cycleway",
    "bridleway", "corridor",
))

# Never routable: not built yet, or not a way to travel along.
SKIP_KINDS = frozenset((
    "construction", "proposed", "raceway", "bus_guideway", "escape",
    "platform", "elevator", "planned", "abandoned", "razed", "disused",
))

NO_ACCESS = ("no", "private")
ONE_WAY_VALUES = ("yes", "true", "1")
REVERSE_ONE_WAY_VALUES = ("-1", "reverse")


def tile_boxes(bbox=DEFAULT_BBOX, size=TILE_SIZE):
    """Split the bounding box into small boxes, so no single query is huge."""
    south, west, north, east = bbox
    boxes = []
    lat = south
    while lat < north - 1e-9:
        lon = west
        while lon < east - 1e-9:
            boxes.append((
                round(lat, 4),
                round(lon, 4),
                round(min(lat + size, north), 4),
                round(min(lon + size, east), 4),
            ))
            lon += size
        lat += size
    return boxes


def overpass_query(box):
    """One Overpass query: every highway way in the box, with its nodes."""
    south, west, north, east = box
    return (
        '[out:json][timeout:120];'
        'way["highway"]({},{},{},{});'
        "out body;>;out skel qt;"
    ).format(south, west, north, east)


def _post(endpoint, query, timeout=180):
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    request = urllib.request.Request(
        endpoint, data=data, headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def download(bbox=DEFAULT_BBOX, cache_dir=None, tile_size=TILE_SIZE,
             retries=4, pause=0.8, log=None):
    """Download every highway way in the box, tile by tile.

    Each tile is cached on disk, so an interrupted download picks up where it
    stopped. Returns the merged ``{"nodes": {...}, "ways": {...}}`` mapping.
    """
    cache = Path(cache_dir) if cache_dir else PROJECT_ROOT / "data" / "osm_tiles"
    cache.mkdir(parents=True, exist_ok=True)
    nodes = {}
    ways = {}
    boxes = tile_boxes(bbox, tile_size)
    for index, box in enumerate(boxes, 1):
        name = "tile_{}_{}.json".format(box[0], box[1])
        path = cache / name
        payload = None
        if path.exists():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                payload = None
        if payload is None:
            query = overpass_query(box)
            for attempt in range(retries):
                for endpoint in OVERPASS_ENDPOINTS:
                    try:
                        payload = _post(endpoint, query)
                        break
                    except Exception:
                        time.sleep(pause + attempt)
                if payload is not None:
                    break
            if payload is None:
                raise RuntimeError(
                    "Could not download the street network for {}".format(box)
                )
            path.write_text(json.dumps(payload), encoding="utf-8")
        for element in payload.get("elements", []):
            if element.get("type") == "node":
                nodes[element["id"]] = (element["lat"], element["lon"])
            elif element.get("type") == "way":
                ways[element["id"]] = element
        if log:
            log("  tile {}/{}  {} ways so far".format(index, len(boxes), len(ways)))
        time.sleep(pause)
    return {"nodes": nodes, "ways": ways}


def _oneway(tags):
    """1 forward, -1 backward, 0 both ways."""
    value = (tags.get("oneway") or "").lower()
    if value in ONE_WAY_VALUES:
        return 1
    if value in REVERSE_ONE_WAY_VALUES:
        return -1
    if (tags.get("junction") or "").lower() in ("roundabout", "circular"):
        return 1
    return 0


def way_access(tags):
    """Return (car, foot, oneway, bridge) for one way's tags, or None."""
    kind = (tags.get("highway") or "").lower()
    if not kind or kind in SKIP_KINDS:
        return None
    if (tags.get("area") or "").lower() == "yes":
        return None
    car = kind in CAR_KINDS
    foot = kind in FOOT_KINDS
    if (tags.get("access") or "").lower() in NO_ACCESS:
        car = foot = False
    if (tags.get("vehicle") or "").lower() in NO_ACCESS:
        car = False
    if (tags.get("motor_vehicle") or "").lower() in NO_ACCESS:
        car = False
    if (tags.get("foot") or "").lower() == "no":
        foot = False
    elif (tags.get("foot") or "").lower() in ("yes", "designated", "permissive"):
        foot = kind not in SKIP_KINDS
    if not car and not foot:
        return None
    return car, foot, _oneway(tags), (tags.get("bridge") or "no").lower() != "no"


def _inside(lat, lon, bbox):
    south, west, north, east = bbox
    return south <= lat <= north and west <= lon <= east


def build_network(raw, bbox=DEFAULT_BBOX):
    """Turn raw Overpass elements into the compact data the page uses.

    Nodes are deduplicated into one array; every way keeps its ordered node
    indices plus the few tags the map and the router need. Ways are clipped to
    the bounding box, so a road that runs off to another city stops at the edge.
    """
    raw_nodes = raw["nodes"]
    node_index = {}
    nodes = []
    ways = []
    for way_id in sorted(raw["ways"]):
        way = raw["ways"][way_id]
        tags = way.get("tags", {})
        access = way_access(tags)
        if access is None:
            continue
        car, foot, oneway, bridge = access
        refs = way.get("nodes") or []
        runs = []
        current = []
        for ref in refs:
            point = raw_nodes.get(ref)
            if point is None or not _inside(point[0], point[1], bbox):
                if len(current) > 1:
                    runs.append(current)
                current = []
                continue
            current.append(ref)
        if len(current) > 1:
            runs.append(current)
        if not runs:
            continue
        name = tags.get("name") or tags.get("name:en") or ""
        ref = tags.get("ref") or ""
        kind = (tags.get("highway") or "").lower()
        for run in runs:
            indices = []
            for ref_id in run:
                index = node_index.get(ref_id)
                if index is None:
                    index = len(nodes)
                    node_index[ref_id] = index
                    lat, lon = raw_nodes[ref_id]
                    nodes.append([round(lat, 6), round(lon, 6)])
                indices.append(index)
            ways.append({
                "k": kind,
                "nm": name,
                "r": ref,
                "o": oneway,
                "b": 1 if bridge else 0,
                "c": 1 if car else 0,
                "f": 1 if foot else 0,
                "n": indices,
            })
    south, west, north, east = bbox
    return {
        "source": "OpenStreetMap contributors, ODbL",
        "attribution_url": "https://www.openstreetmap.org/copyright",
        "bbox": [south, west, north, east],
        "center": [round((south + north) / 2, 6), round((west + east) / 2, 6)],
        "nodes": nodes,
        "ways": ways,
    }


def network_stats(network):
    """A few counts, for the command line output."""
    car_edges = 0
    foot_edges = 0
    bridges = 0
    named = 0
    for way in network["ways"]:
        segments = max(0, len(way["n"]) - 1)
        if way["c"]:
            car_edges += segments
        if way["f"]:
            foot_edges += segments
        if way["b"]:
            bridges += segments
        if way["nm"]:
            named += 1
    return {
        "nodes": len(network["nodes"]),
        "ways": len(network["ways"]),
        "car_segments": car_edges,
        "foot_segments": foot_edges,
        "bridge_segments": bridges,
        "named_ways": named,
    }


def write_network_js(network, path=NETWORK_PATH):
    """Write the network as a JavaScript file the page can load with <script>.

    The JSON is stored gzip-compressed and base64 encoded: about a quarter of the
    size, which keeps the file easy to store and to move around. The page unpacks
    it in the browser with DecompressionStream before drawing the map.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(network, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    packed = base64.b64encode(gzip.compress(body, 9)).decode("ascii")
    path.write_text(
        "// Generated by src/run_street_map.py from OpenStreetMap data (ODbL).\n"
        "// Do not edit by hand: run the script again to refresh it.\n"
        "// Gzip-compressed JSON, base64 encoded; the page unpacks it in the browser.\n"
        'window.ALAMEIN_NETWORK_PACKED = "' + packed + '";\n',
        encoding="utf-8",
    )
    return path


def haversine(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres."""
    radius = 6371008.8
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2.0) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2)
    return 2.0 * radius * math.asin(math.sqrt(a))
