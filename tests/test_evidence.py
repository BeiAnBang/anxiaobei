import csv
import tempfile
import unittest
from pathlib import Path

from anxiaobei.diagnosis import apply_diagnosis
from anxiaobei.evidence import (
    add_claim,
    check_evidence,
    init_evidence,
    load_claims,
    prove_claim,
    set_evidence,
)
from anxiaobei.util import AnxiaobeiError, write_csv
from tests.test_case import make_case


class EvidenceTests(unittest.TestCase):
    def _case(self, tmp: str):
        store = make_case(Path(tmp))
        apply_diagnosis(store)
        return store

    def test_init_selects_tracks_from_diagnosis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            result = init_evidence(store)
            self.assertIn("COMMON", result["tracks"])
            self.assertIn("GENAI-REG", result["tracks"])
            self.assertTrue((store.base / "evidence.csv").exists())
            self.assertTrue((store.base / "claims.csv").exists())
            self.assertGreater(result["evidence"], 0)
            self.assertGreater(result["claims"], 0)

    def test_required_evidence_must_have_file_version_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            init_evidence(store)
            for field, value in (("file_name", ""), ("status", "通过")):
                set_evidence(store, "C-01", field, value)
            result = check_evidence(store)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("evidence.file_name.missing", codes)
            self.assertIn("evidence.version.missing", codes)
            self.assertIn("evidence.date.missing", codes)

    def test_prove_claim_requires_passed_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            init_evidence(store)
            with self.assertRaises(AnxiaobeiError):
                prove_claim(store, "CL-01", "C-01")
            _, rows = load_claims(store.base / "claims.csv")
            claim = next(r for r in rows if r["claim_id"] == "CL-01")
            self.assertEqual(claim["status"], "待证")

    def test_prove_claim_succeeds_with_passed_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            init_evidence(store)
            for field, value in (
                ("status", "通过"),
                ("file_name", "01-营业执照.pdf"),
                ("version", "V1"),
                ("date", "2026-11-01"),
            ):
                set_evidence(store, "C-01", field, value)
            prove_claim(store, "CL-01", "C-01")
            result = check_evidence(store)
            self.assertEqual(
                [i for i in result["issues"] if i["code"] == "claim.evidence.not_passed"],
                [],
            )

    def test_add_claim_rejects_unknown_evidence_only_at_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            init_evidence(store)
            row = add_claim(
                store,
                claim="测试主张",
                claim_type="事实",
                evidence_ids="C-01;X-99",
            )
            self.assertEqual(row["status"], "待证")
            result = check_evidence(store)
            messages = " ".join(i["message"] for i in result["issues"])
            self.assertIn("关联证据不存在：X-99", messages)

    def test_duplicate_evidence_id_is_blocker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = self._case(tmp)
            init_evidence(store)
            path = store.base / "evidence.csv"
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                headers = list(reader.fieldnames or [])
                rows = list(reader)
            rows.append(dict(rows[0]))
            write_csv(path, headers, rows)
            result = check_evidence(store)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("evidence.id.duplicate", codes)


if __name__ == "__main__":
    unittest.main()
