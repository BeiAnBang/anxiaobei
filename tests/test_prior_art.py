import csv
import datetime as dt
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SURVEY_CSV = ROOT / "references/prior-art/skill-survey.csv"
SURVEY_MD = ROOT / "references/prior-art/skill-survey.md"

HEADERS = [
    "id",
    "project",
    "url",
    "type",
    "scale",
    "license",
    "borrowed",
    "adopted_in",
    "not_adopted",
    "checked_on",
]


class PriorArtSurveyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with SURVEY_CSV.open(newline="", encoding="utf-8") as f:
            cls.rows = list(csv.DictReader(f))
        cls.markdown = SURVEY_MD.read_text(encoding="utf-8")

    def test_csv_headers(self) -> None:
        with SURVEY_CSV.open(newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            self.assertEqual(next(reader), HEADERS)

    def test_survey_has_expected_project_count(self) -> None:
        self.assertEqual(len(self.rows), 13)
        self.assertIn("13 个公开项目", self.markdown)

    def test_ids_projects_and_urls_are_unique(self) -> None:
        for field in ("id", "project", "url"):
            values = [row[field] for row in self.rows]
            self.assertEqual(len(values), len(set(values)), field)

    def test_urls_are_public_https_github_links(self) -> None:
        for row in self.rows:
            self.assertTrue(row["url"].startswith("https://github.com/"), row["project"])
            self.assertNotIn(" ", row["url"])

    def test_checked_on_is_one_iso_date_and_matches_markdown(self) -> None:
        dates = {row["checked_on"] for row in self.rows}
        self.assertEqual(len(dates), 1)
        checked_on = dates.pop()
        dt.date.fromisoformat(checked_on)
        self.assertIn(f"调研日期：{checked_on}", self.markdown)

    def test_adopted_paths_exist(self) -> None:
        for row in self.rows:
            for raw in row["adopted_in"].split(";"):
                rel = raw.strip()
                self.assertTrue(rel, row["project"])
                self.assertTrue((ROOT / rel).exists(), f"{row['project']} -> {rel}")

    def test_markdown_covers_every_project(self) -> None:
        for row in self.rows:
            self.assertIn(row["project"], self.markdown)
            self.assertIn(row["url"], self.markdown)

    def test_required_text_is_not_empty(self) -> None:
        for row in self.rows:
            for field in ("type", "scale", "license", "borrowed", "not_adopted"):
                self.assertTrue(row[field].strip(), f"{row['project']} -> {field}")


if __name__ == "__main__":
    unittest.main()
