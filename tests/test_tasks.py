"""Offline consistency checks for the bilingual task catalog and its examples."""

from datetime import date
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://machinesoflovinggrace.ca"
REPO = "https://github.com/MAGROULX/machinesoflovinggrace-contributions"


class TaskCatalogTests(unittest.TestCase):
    def test_tasks_appear_under_the_right_status_in_both_languages(self):
        tasks = json.loads((ROOT / "tasks.json").read_text(encoding="utf-8"))["tasks"]
        guide = (ROOT / "TASKS.md").read_text(encoding="utf-8")
        active, completed = guide.split("## Completed / Terminé")
        self.assertEqual(len(tasks), len({task["id"] for task in tasks}))
        self.assertEqual(guide.count("\n### "), len(tasks))
        for task in tasks:
            with self.subTest(task=task["id"]):
                self.assertIn(task["status"], ("open", "completed"))
                is_open = task["status"] == "open"
                section = active if is_open else completed
                heading = "### " + task["title_en"] + " / " + task["title_fr"]
                self.assertIn(heading, section)
                entry = section.split(heading, 1)[1].split("\n### ", 1)[0]
                self.assertIn("`" + task["id"] + "`", entry)
                for lang in ("en", "fr"):
                    key = ("request_" if is_open else "resolution_") + lang
                    self.assertTrue(task[key].strip())
                    self.assertIn(task[key], entry)
                if task.get("ongoing"):
                    self.assertTrue(is_open)
                    self.assertNotIn("target_record_id", task)
                    self.assertNotIn("draft_url", task)
                    for key in ("index_url", "index_url_fr"):
                        self.assertIn("](" + task[key] + ")", entry)
                    example = "examples/" + task["type"].replace("_", "-") + ".json"
                    self.assertEqual(task["example_url"], REPO + "/blob/main/" + example)
                    self.assertIn("](" + example + ")", entry)
                    self.assertEqual(json.loads((ROOT / example).read_text(encoding="utf-8"))["type"], task["type"])
                else:
                    record = task["target_record_id"]
                    self.assertEqual(task["record_url"], SITE + "/register/" + record + "/")
                    self.assertEqual(task["record_url_fr"], SITE + "/fr/registre/" + record + "/")
                    for key in ("record_url", "record_url_fr", "draft_url" if is_open else "evidence_url"):
                        self.assertIn("](" + task[key] + ")", entry)
                    if not is_open:
                        self.assertNotIn("draft_url", task)
                        self.assertNotIn("#proposal", entry)
                        self.assertIn(date.fromisoformat(task["status_date"]).isoformat(), entry)
