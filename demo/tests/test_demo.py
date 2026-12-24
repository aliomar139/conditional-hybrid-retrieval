"""Demo checks with small stand-in searches. No model download is needed."""

import json
from pathlib import Path
import sys
import unittest

DEMO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DEMO))

from fastapi.testclient import TestClient

import engine as demo
from app import create_app
from src.retention_tradeoff import ConditionalCascade

CORPUS = {
    "1": {"title": "Aspirin and prostaglandin", "abstract": "Aspirin inhibits the production of PGE2. " * 20},
    "2": {"title": "Vitamin B12 deficiency", "abstract": "Low vitamin B12 raises homocysteine in blood."},
    "3": {"title": "Sleep in older adults", "abstract": "Sleep quality and cellular aging were measured."},
    "4": {"title": "Zebrafish fins", "abstract": "Fin regeneration in zebrafish depends on blood supply."},
}
QUERIES = ("aspirin", "vitamin B12 and blood", "aging", "does poor sleep make older adults age faster",
           "completely unrelated words", "blood")


class FixedSearch:
    def __init__(self, *ids):
        self.ids, self.calls = ids, 0

    def retrieve(self, query, top_k=100):
        self.calls += 1
        return [(doc, 1.0 / (i + 1)) for i, doc in enumerate(self.ids)]


def small_engine():
    base = demo.load_experiment()
    return demo.Engine(CORPUS, demo.IndexedBestFieldsBM25(CORPUS), FixedSearch("3", "2", "1"),
                       FixedSearch("4", "3", "2"), base.features, base.fuse, demo.load_gate())


class EngineTests(unittest.TestCase):
    def test_matches_the_experiment_cascade_at_every_target(self):
        engine, routes = small_engine(), set()
        n = len(CORPUS)
        for key, limit in demo.thresholds(engine.gate).items():
            cascade = ConditionalCascade(
                engine.bm25, engine.dense, engine.splade,
                lambda query, ranking: engine.features(query, ranking, engine.bm25.dfs, n),
                engine.fuse, engine.gate, limit)
            for query in QUERIES:
                with self.subTest(target=key, query=query):
                    expected, decision = cascade.run(query, "cascade")
                    result = engine.run(query)
                    escalates = result["gain"] > limit
                    self.assertEqual(result["gain"], decision["predicted_gain"])
                    self.assertEqual(escalates, decision["route"] == "ESCALATE")
                    chosen = result["rankings"]["fusion" if escalates else "bm25"]
                    self.assertEqual(chosen, [doc for doc, _ in expected])
                    routes.add(decision["route"])
        self.assertEqual(routes, {"ESCALATE", "EARLY_EXIT"})

    def test_cascade_time_counts_only_the_steps_it_uses(self):
        times = {"bm25": 1, "gate": 2, "dense": 10, "splade": 20, "fuse": 3}
        self.assertEqual(demo.cascade_ms(times, False), 3)
        self.assertEqual(demo.cascade_ms(times, True), 36)
        self.assertEqual(demo.fusion_ms(times), 34)

    def test_unusable_text_is_refused(self):
        for text in ("", "   ", "???", "ab", "x" * 301, "a " * 3000):
            with self.subTest(text=text[:10]), self.assertRaises(demo.QueryError):
                demo.clean_query(text)
        self.assertEqual(demo.clean_query("  two\n words "), "two words")

    def test_words_missing_from_the_collection_are_flagged(self):
        engine = small_engine()
        self.assertTrue(engine.run("qqqq zzzz")["no_keyword_match"])
        self.assertFalse(engine.run("aspirin")["no_keyword_match"])


class ServerTests(unittest.TestCase):
    def test_search_and_errors(self):
        with TestClient(create_app(small_engine())) as client:
            self.assertEqual(client.get("/mode.json").json(), {"live": True})
            self.assertEqual(client.get("/").status_code, 200)
            answer = client.post("/api/search", json={"query": "aspirin"})
            self.assertEqual(answer.status_code, 200)
            body = answer.json()
            self.assertEqual(body["rankings"]["bm25"][0], "1")
            self.assertLess(len(body["documents"]["1"]["text"]), 330)
            shown = {doc for ranking in body["rankings"].values() for doc in ranking}
            self.assertEqual(shown, set(body["documents"]))
            for bad in ({"query": ""}, {"query": "?!"}, {"query": "x" * 5000}, {}):
                self.assertEqual(client.post("/api/search", json=bad).status_code, 422)


class RecordedResultsTests(unittest.TestCase):
    """The saved page data must agree with itself."""

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((DEMO / "web" / "recorded.json").read_text(encoding="utf-8"))

    def test_every_shown_abstract_has_its_text(self):
        self.assertEqual(len(self.data["claims"]), 300)
        for claim in self.data["claims"]:
            for ranking in claim["rankings"].values():
                self.assertTrue(set(ranking) <= set(self.data["documents"]))
            for doc, ranks in claim["relevant"].items():
                for name, rank in ranks.items():
                    if rank and rank <= demo.SHOWN:
                        self.assertEqual(claim["rankings"][name][rank - 1], doc)

    def test_thresholds_and_exit_counts(self):
        limits = demo.thresholds(demo.load_gate())
        self.assertEqual(self.data["thresholds"], limits)
        for key, limit in limits.items():
            exits = sum(claim["gain"] <= limit for claim in self.data["claims"])
            self.assertEqual(self.data["summary"]["cascade" + key]["exits"], exits)


if __name__ == "__main__":
    unittest.main()
