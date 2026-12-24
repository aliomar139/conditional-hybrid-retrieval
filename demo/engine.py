"""Runs the frozen cascade on SciFact and explains each decision.

Nothing is re-implemented here. The retrievers, features, gate weights and
fusion are the ones used in the experiments. This file adds timing, input
checks and a result that is easy to display.
"""

import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import threading
import time

DEMO = Path(__file__).resolve().parent
PROJECT = DEMO.parent / "cascaded-blended-rag"
CACHE = Path(os.environ.get("DEMO_CACHE", DEMO / ".cache"))
# Built by the retrievers themselves, which takes over half an hour on a CPU.
# They check its fingerprint and rebuild it if the collection or model differs.
INDEX = DEMO / "index"
sys.path.insert(0, str(PROJECT))

from data_loader import download_and_load_scifact
from src.indexed_bm25 import IndexedBestFieldsBM25
from src.retention_tradeoff import predict_gain

TOP_K = 100
SHOWN = 10
SNIPPET = 320
MIN_CHARS, MAX_CHARS = 3, 300
METHODS = ("bm25", "dense", "splade", "fusion")


class QueryError(ValueError):
    """The text cannot be searched. The message is safe to show."""


def clean_query(text):
    query = " ".join(str(text).split())
    if len(query) < MIN_CHARS or not re.search(r"\w", query):
        raise QueryError("Type a few words to search for.")
    if len(query) > MAX_CHARS:
        raise QueryError(f"Keep it under {MAX_CHARS} characters.")
    return query


def load_experiment():
    """Import the module that holds the frozen features and fusion."""
    path = PROJECT / "experiments" / "12_calibrate_nfcorpus_train_check_dev.py"
    spec = importlib.util.spec_from_file_location("frozen_nfcorpus_retrieval", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_gate():
    path = PROJECT / "results" / "nfcorpus_frozen_retention_routers.json"
    return json.loads(path.read_text(encoding="utf-8"))["routers"]["ridge11"]


def thresholds(gate):
    return {key: policy["threshold"] for key, policy in gate["policies"].items()}


def snippet(text):
    if len(text) <= SNIPPET:
        return text
    return text[:SNIPPET].rsplit(" ", 1)[0] + " ..."


def cascade_ms(times, escalates):
    first = times["bm25"] + times["gate"]
    return first + times["dense"] + times["splade"] + times["fuse"] if escalates else first


def fusion_ms(times):
    return times["bm25"] + times["dense"] + times["splade"] + times["fuse"]


class Engine:
    def __init__(self, corpus, bm25, dense, splade, features, fuse, gate):
        self.corpus, self.bm25, self.dense, self.splade = corpus, bm25, dense, splade
        self.features, self.fuse, self.gate = features, fuse, gate
        # The tokenizers are not safe to call from two threads at once.
        self.lock = threading.Lock()

    @classmethod
    def load(cls, cache=CACHE):
        base = load_experiment()
        corpus, _, _ = download_and_load_scifact(str(Path(cache) / "raw"))
        return cls(corpus, IndexedBestFieldsBM25(corpus),
                   base.DenseRetriever(corpus, cache_dir=str(INDEX)),
                   base.SPLADERetriever(corpus, cache_dir=str(INDEX)),
                   base.features, base.fuse, load_gate())

    def run(self, text):
        """Run every search once and report what the gate would have used.

        All searches run so the page can show what was skipped. The time of
        the cascade counts only the steps its own route needs.
        """
        query = clean_query(text)
        times = {}

        def timed(name, call):
            start = time.perf_counter()
            value = call()
            times[name] = (time.perf_counter() - start) * 1000
            return value

        with self.lock:
            bm25 = timed("bm25", lambda: self.bm25.retrieve_only(query, TOP_K))
            gain = timed("gate", lambda: predict_gain(
                self.gate, self.features(query, bm25, self.bm25.dfs, len(self.corpus))))
            dense = timed("dense", lambda: self.dense.retrieve(query, TOP_K))
            splade = timed("splade", lambda: self.splade.retrieve(query, TOP_K))
            fusion = timed("fuse", lambda: self.fuse([bm25, dense, splade]))
        rankings = {"bm25": bm25, "dense": dense, "splade": splade, "fusion": fusion}
        return {
            "query": query,
            "gain": gain,
            "times": times,
            "no_keyword_match": not bm25 or bm25[0][1] <= 0,
            "rankings": {name: [doc for doc, _ in ranking] for name, ranking in rankings.items()},
        }

    def present(self, result):
        """Shorten a result to what the page shows, with document text."""
        shown = {name: ids[:SHOWN] for name, ids in result["rankings"].items()}
        ids = {doc for ranking in shown.values() for doc in ranking}
        return {
            "query": result["query"],
            "gain": round(result["gain"], 5),
            "times": {name: round(ms, 2) for name, ms in result["times"].items()},
            "no_keyword_match": result["no_keyword_match"],
            "rankings": shown,
            "documents": {doc: self.document(doc) for doc in sorted(ids)},
        }

    def document(self, doc):
        return {"title": self.corpus[doc]["title"], "text": snippet(self.corpus[doc]["abstract"])}
