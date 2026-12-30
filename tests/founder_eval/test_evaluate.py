from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from evaluate import evaluate

class Tests(unittest.TestCase):
    def run_case(self, truth, preds):
        with TemporaryDirectory() as d:
            a,b = Path(d)/"labels.csv", Path(d)/"pred.csv"
            a.write_text("case_id,label\n"+truth,encoding="utf-8")
            b.write_text("case_id,prediction\n"+preds,encoding="utf-8")
            return evaluate(a,b)
    def test_counts(self):
        r=self.run_case("أ,1\nb,1\nc,0\nd,0","d,0\nc,1\nb,1\nأ,0")
        self.assertEqual([r[k] for k in ("tp","tn","fp","fn")],[1]*4)
        self.assertEqual(r["missed_ids"],["أ"])
        self.assertEqual(r["precision"],0.5)
    def test_undefined(self):
        self.assertIsNone(self.run_case("a,0","a,0")["recall"])
    def test_missing(self):
        with self.assertRaises(ValueError): self.run_case("a,1\nb,0","a,1")
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.run_case("a,1","a,1\na,0")
    def test_invalid(self):
        with self.assertRaises(ValueError): self.run_case("a,2","a,1")
    def test_empty(self):
        with self.assertRaises(ValueError): self.run_case("","")
    def test_recall_is_not_precision(self):
        r=self.run_case("".join(f"{i},{int(i<25)}\n" for i in range(49)),
                        "".join(f"{i},{int(i!=24)}\n" for i in range(49)))
        self.assertEqual((r["recall"],r["precision"]),(0.96,0.5))
