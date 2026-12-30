"""Artificial inputs exercise scoring arithmetic only. No ASR quality claim."""
import unittest
import test_media_eval as evaluation


class SpeechScoring(unittest.TestCase):
    def setUp(self):
        self.labels=[dict(start=0,end=1,text="كوب"),dict(start=1,end=2,text="of"),
                     dict(start=2,end=3,text="TEA")]
        self.row=dict(start=0,end=3,reference="كوب of Tea!",timed_reference=self.labels)
        self.rule=dict(min_clips=1,min_words=3,max_wer=0.4,max_cer=0.5,min_timing_coverage=0.6,
                       max_word_start_mae_s=0.2,max_word_end_mae_s=0.2)

    def score(self,words):
        row=dict(seconds=1,duration=3,rejected_asr=0,
                 **evaluation.errors(self.row["reference"]," ".join(w["text"] for w in words)),
                 **evaluation.timing(self.row,words,3))
        return evaluation.aggregate([row])

    def test_matched_word_times(self):
        words=[dict(start=0.25,end=1,text="كوب"),dict(start=2,end=2.75,text="tea")]
        result=self.score(words)
        self.assertEqual((result["wer"],result["timing_coverage"]),(1/3,2/3))
        self.assertEqual((result["word_start_mae_s"],result["word_end_mae_s"]),(0.125,0.125))
        self.assertEqual(evaluation.qualify(result,self.rule),"THRESHOLDS_MET_PENDING_LABEL_AUDIT")
        self.assertEqual(evaluation.qualify(result,dict(self.rule,min_timing_coverage=0.7)),"FAIL")
        self.assertEqual(evaluation.qualify(result,dict(self.rule,max_word_end_mae_s=0.1)),"FAIL")
        self.assertEqual(evaluation.qualify(result,dict(self.rule,min_words=4)),"INCONCLUSIVE")

    def test_missing_speech_and_labels(self):
        self.assertEqual(evaluation.qualify(evaluation.aggregate([]),self.rule),"INCONCLUSIVE")
        result=self.score([])
        self.assertEqual(result["timing_coverage"],0)
        self.assertIsNone(result["word_start_mae_s"])
        self.assertEqual(evaluation.qualify(result,self.rule),"FAIL")
        result=self.score(self.labels)
        self.assertEqual(evaluation.qualify(dict(result,rejected_asr=1),self.rule),"FAIL")
        self.assertEqual(evaluation.qualify(dict(result,timed_words=0),self.rule),"INCONCLUSIVE")

    def test_alignment_and_label_consistency(self):
        words=[dict(start=0,end=0.2,text="before"),*self.labels]
        result=self.score(words)
        self.assertEqual((result["matched_words"],result["word_start_mae_s"]),(3,0))
        self.assertEqual(self.score([dict(w,text="x") for w in self.labels])["matched_words"],0)
        for key,value in (("reference","wrong"),("start",0.1),("end",2),("timed_reference",[])):
            with self.assertRaises(ValueError):
                evaluation.timing(dict(self.row,**{key:value}),self.labels,3)

    def test_policy_is_bound_to_all_four_cohorts(self):
        groups=("english","arabic","saudi_dialect","mixed_natural")
        rules={k:self.rule for k in groups}
        policy=dict(manifest_sha256="a"*64,model_sha256="b"*64,thresholds=rules)
        def validate(**changes):
            return evaluation.validate_policy(dict(policy,**changes),"a"*64,"b"*64)
        self.assertEqual(validate(),rules)
        for change in (dict(manifest_sha256="x"),dict(model_sha256="x"),
                       dict(thresholds={"arabic":self.rule}),
                       dict(thresholds=dict(rules,english=dict(self.rule,min_clips=True))),
                       dict(thresholds=dict(rules,mixed_natural=dict(self.rule,min_timing_coverage=0)))):
            with self.assertRaises(ValueError):
                validate(**change)

    def test_pinned_population(self):
        import json
        frozen=json.loads((evaluation.root/"docs/flowstack/v2/media/measurements.json").read_bytes())
        for locale in ("en_us","ar_eg"):
            data=frozen["cohorts"][locale]
            result=evaluation.aggregate(data["rows"])
            for field in ("n","wer","cer","reference_words"):
                self.assertEqual(result[field],data["summary"][field])
            # Placeholder strings check only the recorded token and character counts.
            rows=[]
            for item in data["rows"]:
                spaces=item["word_reference"]-1
                rows.append(dict(audio=item["utterances"][0],sha256=item["input_sha256"][0],
                                 reference="a "*spaces+"b"*(item["character_reference"]-spaces)))
            evaluation.verify_sample(locale,rows)
            rows[0]["sha256"]="0"*64
            with self.assertRaises(ValueError):
                evaluation.verify_sample(locale,rows)

    def test_independent_cohorts_do_not_borrow_coverage(self):
        from unittest.mock import patch
        import transcript
        import json
        from pathlib import Path
        path=Path("approved")/"labels.json"
        item=dict(self.row,file="sample.mp4",sha256="c"*64,cohort="mixed_natural",
                  natural=True,authorized=True,independent=True)
        result=dict(duration=3,clip_sha256=item["sha256"],transcript=self.labels,rejected_asr=[])
        policy={cohort:self.rule for cohort in evaluation.COHORTS}
        with (patch.object(Path,"resolve",lambda path,**kw:path),
              patch.object(Path,"is_file",return_value=True),
              patch.object(transcript,"_load",return_value=[item]),
              patch.object(evaluation,"sha",return_value=item["sha256"]),
              patch.object(evaluation.media,"analyze",return_value=result)):
            report=evaluation.private_cases(path,None,policy)
            self.assertEqual(report["mixed_natural"]["summary"]["decision"],
                             "THRESHOLDS_MET_PENDING_LABEL_AUDIT")
            for cohort in ("english","arabic","saudi_dialect"):
                self.assertEqual(report[cohort]["summary"]["decision"],"INCONCLUSIVE")
            self.assertNotIn("sample.mp4",json.dumps(report))
            self.assertNotIn("TEA",json.dumps(report))
            item["natural"]=False
            with self.assertRaises(ValueError):
                evaluation.private_cases(path,None,policy)
            item.update(natural=True,reference="only English")
            with self.assertRaisesRegex(ValueError,"both Arabic and Latin"):
                evaluation.private_cases(path,None,policy)
