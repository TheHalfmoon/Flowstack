from campaign_lab import interval,results
from engine import Store
from pathlib import Path
import tempfile,unittest


class Experiments(unittest.TestCase):
    def test_published_formula(self):
        self.assertEqual(interval(0,10),[0.,.277533])
        self.assertEqual(interval(10,10),[.722467,1.])
        self.assertEqual(interval(50,100),[.403832,.596168])
        for pair in [(2,1),(0,0),(-1,2),(True,1)]:
            with self.assertRaises(ValueError):interval(*pair)
    def test_denominator_and_partition(self):
        r=dict(campaign="Tea",variant="A",metric="click",hypothesis="new hook",
               trials=10,successes=1,id="one",date="2026-01-01")
        rows=[r,dict(r,id="two",successes=17,trials=90,date="2026-01-03"),
              dict(r,hypothesis="different question"),dict(r,metric="save"),dict(r,variant="B")]
        output=results(list(reversed(rows)))
        self.assertEqual(len(output),4)
        large,=[x for x in output if x["trials"]==100]
        self.assertEqual((large["ids"],large["rate"],large["batches"]),(["one","two"],.18,2))
        self.assertIsNone(large["causal_effect"])
    def test_opening_only(self):
        with tempfile.TemporaryDirectory() as folder:
            for empty in (True,False):
                db=Store(Path(folder)/str(empty),examples=not empty)
                for lang in ("ar","en"):
                    args=dict(product="Cup",language=lang)
                    r=db.request("call",dict(**db.request("token"),name="generate_campaign",arguments=args))
                    plan,=r["items"]
                    a,b=plan["variants"]
                    self.assertNotEqual(a["opening"],b["opening"])
                    self.assertEqual((a["opening_visual"],a["test_day"]),(b["opening_visual"],b["test_day"]))
                    self.assertTrue(plan["common_script"])
                    self.assertTrue(plan["review_required"])
                    self.assertTrue(("المشاهدين" in plan["method"])==(lang=="ar"))
                    if empty:self.assertTrue(a["source_id"] is None and b["source_id"] is None)
                    else:self.assertIn(a["source_id"],r["evidence"])
