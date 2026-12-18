"""Build the street data for the interactive Alamein map.

Examples:
    python src/run_street_map.py              # rebuild map/network.js from the cached download
    python src/run_street_map.py --download    # download the streets from OpenStreetMap again

The page itself (``map/index.html``) is plain HTML, JavaScript and CSS; this
script only prepares its data. The station graph, the GUI and the command line
are untouched by it.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from core import street_network

PROJECT_ROOT = street_network.PROJECT_ROOT


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Build the street network data used by the Alamein map page.",
    )
    parser.add_argument(
        "--download", action="store_true",
        help="download the streets from OpenStreetMap again instead of reusing the cache",
    )
    parser.add_argument(
        "--bbox", nargs=4, type=float, metavar=("SOUTH", "WEST", "NORTH", "EAST"),
        default=list(street_network.DEFAULT_BBOX),
        help="area to download (default: New Alamein City and the university)",
    )
    parser.add_argument(
        "--output", default=str(street_network.NETWORK_PATH),
        help="where to write the JavaScript data file",
    )
    parser.add_argument(
        "--raw", default=str(street_network.RAW_PATH),
        help="where to keep the merged raw download",
    )
    return parser.parse_args(argv)


def load_raw(bbox, download, raw_path):
    """Use the merged download when it exists, otherwise the tile cache."""
    raw_path = Path(raw_path)
    if not download and raw_path.exists():
        stored = json.loads(raw_path.read_text(encoding="utf-8"))
        return {
            "nodes": {int(key): tuple(value) for key, value in stored["nodes"].items()},
            "ways": {int(key): value for key, value in stored["ways"].items()},
        }
    if not download:
        cache = PROJECT_ROOT / "data" / "osm_tiles"
        if not cache.exists() or not any(cache.glob("tile_*.json")):
            print("No cached download found, downloading from OpenStreetMap...")
            download = True
    if download:
        print("Downloading the street network from OpenStreetMap...")
        raw = street_network.download(bbox, log=print)
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(json.dumps({
            "nodes": {str(key): list(value) for key, value in raw["nodes"].items()},
            "ways": {str(key): value for key, value in raw["ways"].items()},
        }), encoding="utf-8")
        return raw
    print("Rebuilding from the cached download in data/osm_tiles ...")
    raw = {"nodes": {}, "ways": {}}
    for tile in sorted((PROJECT_ROOT / "data" / "osm_tiles").glob("tile_*.json")):
        payload = json.loads(tile.read_text(encoding="utf-8"))
        for element in payload.get("elements", []):
            if element.get("type") == "node":
                raw["nodes"][element["id"]] = (element["lat"], element["lon"])
            elif element.get("type") == "way":
                raw["ways"][element["id"]] = element
    return raw


def main(argv=None):
    args = parse_args(argv)
    started = time.time()
    raw = load_raw(tuple(args.bbox), args.download, args.raw)
    print("Raw download: {} nodes, {} ways".format(len(raw["nodes"]), len(raw["ways"])))
    network = street_network.build_network(raw, bbox=tuple(args.bbox))
    stations_path = PROJECT_ROOT / "data" / "stations.json"
    if stations_path.exists():
        data = json.loads(stations_path.read_text(encoding="utf-8"))
        network["stations"] = [
            {
                "id": station_id,
                "name": station.get("name", station_id),
                "lat": station["lat"],
                "lon": station["lon"],
                "available": bool(station.get("available", False)),
            }
            for station_id, station in data.get("stations", {}).items()
            if "lat" in station and "lon" in station
        ]
    stats = street_network.network_stats(network)
    print("Street network for the map:")
    print("  {} nodes".format(stats["nodes"]))
    print("  {} ways ({} named)".format(stats["ways"], stats["named_ways"]))
    print("  {} segments a car can drive".format(stats["car_segments"]))
    print("  {} segments a pedestrian can walk".format(stats["foot_segments"]))
    print("  {} bridge segments".format(stats["bridge_segments"]))
    path = street_network.write_network_js(network, args.output)
    size = Path(path).stat().st_size / 1e6
    print("Wrote {} ({:.2f} MB) in {:.1f}s".format(path, size, time.time() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
