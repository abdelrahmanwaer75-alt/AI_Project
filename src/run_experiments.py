"""Run the UCS / A* comparison on every station pair and save the table."""
from pathlib import Path

from core.experiment import compare_all_pairs, format_summary, format_table, summarize
from core.graph import build_graph, load_data

OUTPUT = Path(__file__).resolve().parents[1] / "tests" / "experiment_results.txt"


def main():
    data = load_data()
    stations = data["stations"]
    graph = build_graph(data)
    rows = compare_all_pairs(graph, stations)
    text = "\n".join((
        "UCS vs A* on every ordered pair of available stations",
        "",
        format_table(rows),
        "",
        format_summary(summarize(rows)),
        "",
    ))
    print(text)
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"Saved to {OUTPUT}")


if __name__ == "__main__":
    main()
