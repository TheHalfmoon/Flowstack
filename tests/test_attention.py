import unittest
import attention as a

class Attention(unittest.TestCase):
    def test_no_future_leak(self):
        data=[100]*(a.DAYS+1)
        data[a.SPLIT]=300
        threshold,rows,excluded=a.cases(data)
        self.assertEqual((threshold,rows[0],excluded),(100,(True,True,True),{}))
        data[a.SPLIT+1]=1
        self.assertEqual(a.cases(data)[1][0],(False,True,True))
        data[a.SPLIT+1]=None
        self.assertEqual(a.cases(data)[2],{"missing_label":1,"missing_input":13})
        data[0]=None
        self.assertIsNone(a.cases(data)[0])

    def test_ratios(self):
        out=a.score([(1,1),(1,0),(0,1),(0,0)],1)
        self.assertEqual((out["precision"],out["recall"],out["false_positive_rate"],out["weighted_cost"]),(.5,.5,.5,3))
        with self.assertRaises(ValueError):a.run(False)
