import os
import tempfile
import unittest

from signpost.graph import Store, _terms
from signpost.seed import seed


class SignpostTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.path = os.path.join(cls.tmp, "signpost.rl")
        seed(cls.path, verbose=False)

    @classmethod
    def tearDownClass(cls):
        os.remove(cls.path)
        os.rmdir(cls.tmp)

    def setUp(self):
        self.store = Store(self.path, read_only=True)

    def tearDown(self):
        self.store.close()

    # -- the store ---------------------------------------------------------
    def test_store_shape(self):
        stats = self.store.stats()
        self.assertEqual(stats["nodes"], 68)
        self.assertGreater(stats["relationships"], 140)
        self.assertEqual(stats["by_kind"]["Service"], 12)
        self.assertEqual(stats["by_kind"]["Task"], 6)

    def test_every_task_targets_a_service(self):
        for task in self.store.tasks():
            self.assertTrue(task["targets"], task["id"])

    # -- the pack ----------------------------------------------------------
    def test_pack_ranks_evidence_and_the_live_decision(self):
        ctx = self.store.context("T-101", 1200)
        ids = [i["id"] for i in ctx["items"] if i["included"]]
        self.assertIn("INC-108", ids)
        self.assertIn("INC-117", ids)
        self.assertIn("ADR-031", ids)
        # the superseded decision must not be handed over as current truth
        self.assertNotIn("ADR-014", ids)

    def test_superseded_decision_is_reported_with_its_successor(self):
        ctx = self.store.context("T-101", 1200)
        notes = {n["id"]: n for n in ctx["notes"]["superseded"]}
        self.assertIn("ADR-014", notes)
        self.assertEqual(notes["ADR-014"]["successor"]["id"], "ADR-031")

    def test_every_item_explains_a_path_back_to_the_task(self):
        ctx = self.store.context("T-102", 1200)
        for item in ctx["items"]:
            self.assertEqual(item["path"][0]["id"], item["id"])
            self.assertEqual(item["path"][-1]["id"], ctx["task"]["id"])
            self.assertGreaterEqual(item["hops"], 1)

    def test_budget_is_respected(self):
        for budget in (400, 800, 1600):
            ctx = self.store.context("T-103", budget)
            used = sum(i["tokens"] for i in ctx["items"] if i["included"])
            self.assertLessEqual(used, budget)
            self.assertGreater(used, 0)

    def test_budget_changes_what_survives(self):
        small = self.store.context("T-101", 400)
        large = self.store.context("T-101", 2200)
        self.assertLess(
            sum(1 for i in small["items"] if i["included"]),
            sum(1 for i in large["items"] if i["included"]),
        )

    def test_stale_docs_are_flagged(self):
        ctx = self.store.context("T-101", 1600)
        flagged = [i for i in ctx["items"] if "cites-superseded" in i["flags"]]
        self.assertTrue(flagged, "expected at least one doc citing a superseded decision")
        self.assertIn("DOC-incident-review", [i["id"] for i in flagged])

    def test_owners_come_from_the_graph(self):
        ctx = self.store.context("T-105", 1200)
        names = {o["name"] for o in ctx["notes"]["owners"]}
        self.assertIn("Yuki Sato", names)

    # -- the contrast ------------------------------------------------------
    def test_keyword_search_surfaces_stale_material(self):
        kw = self.store.keyword_baseline("T-101", limit=6)
        ids = [r["id"] for r in kw["results"]]
        self.assertIn("ADR-014", ids)
        self.assertGreaterEqual(kw["dead_in_top"], 1)

    def test_keyword_search_misses_what_the_graph_finds(self):
        """The graph excludes the superseded decision; the keyword list keeps it."""
        ctx = self.store.context("T-101", 1200)
        pack = [i["id"] for i in ctx["items"] if i["included"]]
        kw = [r["id"] for r in self.store.keyword_baseline("T-101", limit=6)["results"]]
        self.assertIn("ADR-014", kw)
        self.assertNotIn("ADR-014", pack)

    def test_graph_pack_leads_with_current_material(self):
        ctx = self.store.context("T-101", 1200)
        top_ids = [i["id"] for i in ctx["items"] if i["included"]][:3]
        self.assertNotIn("ADR-014", top_ids)

    # -- text handling -----------------------------------------------------
    def test_terms_meet_across_inflections(self):
        self.assertIn("charge", _terms("charged"))
        self.assertIn("charge", _terms("charges"))
        self.assertIn("retry", _terms("retries"))
        self.assertIn("retry", _terms("retried"))

    def test_markdown_pack_is_pasteable(self):
        ctx = self.store.context("T-105", 800)
        md = self.store.render_markdown(ctx)
        self.assertIn("# Context pack: Rotate auth signing keys", md)
        self.assertIn("ADR-052", md)
        self.assertIn("who owns", md.lower())


if __name__ == "__main__":
    unittest.main()
