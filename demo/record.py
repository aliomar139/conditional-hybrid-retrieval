"""Record real results for the 300 SciFact test claims, for the static page.

    python demo/record.py

Rankings come from one run. Times are the median of several warmed runs.
"""

import argparse
import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import CACHE, DEMO, METHODS, Engine, cascade_ms, download_and_load_scifact, fusion_ms, thresholds

OUTPUT = DEMO / "web" / "recorded.json"


def recall(ranking, relevant):
    return len(set(ranking) & relevant) / len(relevant)


def summarize(claims, gate):
    """Average every method over all claims, on the full top 100."""
    def row(recalls, times, exits=None):
        result = {"recall": round(statistics.fmean(recalls), 4), "ms": round(statistics.fmean(times), 2)}
        if exits is not None:
            result["exits"] = exits
        return result

    alone = {"bm25": lambda t: t["bm25"], "dense": lambda t: t["dense"],
             "splade": lambda t: t["splade"], "fusion": fusion_ms}
    summary = {name: row([recall(c["rankings"][name], c["relevant"]) for c in claims],
                         [alone[name](c["times"]) for c in claims]) for name in METHODS}
    for key, limit in thresholds(gate).items():
        runs = [c["gain"] > limit for c in claims]
        summary["cascade" + key] = row(
            [recall(c["rankings"]["fusion" if up else "bm25"], c["relevant"]) for c, up in zip(claims, runs)],
            [cascade_ms(c["times"], up) for c, up in zip(claims, runs)], runs.count(False))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    engine = Engine.load()
    _, queries, qrels = download_and_load_scifact(str(CACHE / "raw"))
    for query in list(queries.values())[:5]:
        engine.run(query)

    passes = [{qid: engine.run(query) for qid, query in queries.items()} for _ in range(args.repeats)]
    claims, shown, documents = [], [], {}
    for qid in queries:
        result = passes[0][qid]
        result["times"] = {step: statistics.median(p[qid]["times"][step] for p in passes)
                           for step in result["times"]}
        result["relevant"] = {doc for doc, grade in qrels[qid].items() if grade > 0}
        claims.append(result)
        page = engine.present(result)
        documents.update(page.pop("documents"))
        # Rank of each relevant abstract in the full top 100, or null.
        page["relevant"] = {
            doc: {name: (ids.index(doc) + 1 if doc in ids else None) for name, ids in result["rankings"].items()}
            for doc in sorted(result["relevant"])}
        for doc in result["relevant"]:
            documents.setdefault(doc, engine.document(doc))
        shown.append(page)

    data = {"thresholds": thresholds(engine.gate), "repeats": args.repeats,
            "summary": summarize(claims, engine.gate), "claims": shown, "documents": documents}
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(json.dumps(data["summary"], indent=1))
    print(f"{len(shown)} claims, {len(documents)} abstracts, {OUTPUT.stat().st_size / 1e6:.1f} MB: {OUTPUT}")


if __name__ == "__main__":
    main()
