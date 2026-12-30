"""FS05 scenario decisions, chronology, evidence closure and absence handling."""
import copy
import random
import unittest
import ledger
import scenarios
from scenario_fixture import dataset, assert_expected

NAMES = ("diagnose", "competitors", "ideas", "meta_ads")

class Decisions(unittest.TestCase):
    def setUp(self):
        self.archive = {}
        rows = ledger.project([ledger.normalize(r) for r in dataset()["observations"]], self.archive)
        self.view = dict(rows=rows, as_of="2026-12-16")

    def test_decisions(self):
        for name in NAMES:
            for language in ("en", "ar"):
                with self.subTest(name=name, language=language):
                    args = dict(language=language, product="Travel mug", brand="Atlas")
                    result = scenarios.run(self.view,name,args)
                    assert_expected(name,result,language)
                    self.assertLessEqual(set(result["evidence"]),set(self.archive))
                    shuffled = copy.deepcopy(self.view)
                    random.Random(3).shuffle(shuffled["rows"])
                    self.assertEqual(result,scenarios.run(shuffled,name,args))

    def test_absent(self):
        for name in NAMES:
            result = scenarios.run(self.view,name,{"brand":"Missing"})
            self.assertFalse(result["evidence"])
            x, = result["items"]
            self.assertTrue(x["insufficient"])
            self.assertEqual(x["coverage"],0)
            self.assertIsNone(x["latest"])
            self.assertTrue(all(i["hypothesis"] and i["evidence"] is None for i in x.get("concepts",[])))
            self.assertFalse(x.get("ads") or x.get("scripts") or x.get("posts") or x.get("raw"))

    def test_sparse_mixed_and_stale(self):
        for stamp, stale in (("2026-12-23",False), ("2026-12-24",True)):
            for name in NAMES:
                x, = scenarios.run(self.view,name,{"as_of":stamp})["items"]
                self.assertEqual(x["stale"],stale)
        sparse = dict(rows=ledger.project(dataset()["observations"][:2]),as_of="2026-12-03")
        x, = scenarios.run(sparse,"diagnose",{"language":"ar"})["items"]
        self.assertTrue(x["insufficient"])
        self.assertEqual(2,len(x["posts"]))
        self.assertIn("Mug",x["posts"][0]["hook"])
        self.assertIn("كوب",x["posts"][0]["hook"])
        self.assertIsNone(x["posts"][0]["lift"])
        self.assertIn("ثلاثة",x["posts"][0]["uncertainty"])
        x, = scenarios.run(sparse,"competitors",{})["items"]
        self.assertFalse(x["relative"] or x["patterns"])

    def test_invalid_inputs(self):
        for args in (dict(language="xx"), dict(as_of="2030-02-30"),dict(product="x"*61)):
            with self.assertRaises(ValueError):
                scenarios.run(self.view,"ideas",args)
