"""Check the published research edition and each pending draft offline."""

import json
from pathlib import Path
from unittest import TestCase
from urllib.parse import urlsplit

import postral


class MedScaleEdition(TestCase):
    def test_report_contract(self):
        data = json.loads(Path(__file__).with_name("medscale.json").read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "flowstack/medscale/1")
        sources = {entry["id"]: entry for entry in data["sources"]}
        self.assertEqual(len(sources), len(data["sources"]))
        self.assertTrue(all(s["accessed_at"] <= data["as_of"] for s in sources.values()))
        self.assertTrue(all(urlsplit(s["url"]).scheme == "https" for s in sources.values()))
        sections = {s["id"]: s["items"] for s in data["sections"]}
        self.assertEqual(len(sections), 12)
        self.assertEqual(len(sections["opportunities"]), 5)
        self.assertEqual(len(sections["ads"]), 3)
        self.assertEqual(len(sections["calendar"]), 7)
        ids, cited = set(), set()
        for section in data["sections"]:
            for language in ("en", "ar"):
                self.assertTrue(section["title"][language] and section["summary"][language])
            for item in section["items"]:
                self.assertNotIn(item["id"], ids)
                ids.add(item["id"])
                self.assertTrue(item["evidence"])
                cited.update(item["evidence"])
                self.assertIn(item["quality"], ("observed", "inference", "gap", "proposal"))
                self.assertTrue(item["body"]["en"] and item["title"]["en"])
                self.assertRegex(item["body"]["ar"], r"[\u0600-\u06ff]")
        self.assertEqual(cited, set(sources))

        slots, draft_ids = set(), set()
        for record in data["drafts"]:
            day, lang, proposal = record["day"], record["language"], record["proposal"]
            postral.verify(proposal)
            self.assertNotIn((day, lang), slots)
            slots.add((day, lang))
            draft = proposal["draft"]
            self.assertNotIn(draft["id"], draft_ids)
            draft_ids.add(draft["id"])
            self.assertEqual(proposal["approval"], "pending")
            self.assertEqual(draft["op"], "draft")
            self.assertEqual(draft["account"], "threads")
            self.assertLessEqual(len(draft["body"]), 500)
            source, = proposal["sources"]
            self.assertIn(source["id"], sections["calendar"][day-1]["evidence"])
            self.assertEqual(source["source"], sources[source["id"]]["url"])
        self.assertEqual(slots, {(day, lang) for day in range(1, 8) for lang in ("en", "ar")})
