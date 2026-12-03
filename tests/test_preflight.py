import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from anxiaobei.diagnosis import apply_diagnosis
from anxiaobei.evidence import init_evidence, load_evidence, set_evidence
from anxiaobei.preflight import preflight
from anxiaobei.util import write_csv
from tests.test_case import make_case


def prepared(tmp: str):
    store = make_case(Path(tmp))
    apply_diagnosis(store)
    init_evidence(store)
    for key, value in (
        ("credit_code", "91330100MA2ABCDE12"),
        ("domain", "demo.example.com"),
        ("icp_number", "浙ICP备2026000001号"),
        ("app_package", "com.example.demo"),
        ("model_name", "云枢YS-3"),
        ("model_filing_number", "网信备33010000000000001号"),
        ("safety_officer", "陈默"),
    ):
        store.fact_set(key, value)
    return store


def pass_required(store) -> list[dict[str, str]]:
    headers, rows = load_evidence(store.base / "evidence.csv")
    for row in rows:
        if (row.get("required") or "").strip() == "必交":
            row["status"] = "通过"
            row["file_name"] = row.get("file_name") or "材料.pdf"
            row["version"] = "V1"
            row["date"] = "2026-11-01"
            row["reviewer"] = "复核人"
    write_csv(store.base / "evidence.csv", headers, rows)
    return rows


class PreflightTests(unittest.TestCase):
    def test_missing_diagnosis_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            result = preflight(store)
            self.assertEqual(result["result"], "blocked")
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("diagnosis.missing", codes)

    def test_stale_diagnosis_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            store.set("intake.public_opinion", "no")
            result = preflight(store)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("diagnosis.stale", codes)

    def test_unpassed_required_evidence_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            result = preflight(store)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("evidence.required.pending", codes)

    def test_all_required_passed_is_not_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            pass_required(store)
            result = preflight(store)
            self.assertNotEqual(result["result"], "blocked")
            codes = [issue["code"] for issue in result["issues"]]
            self.assertNotIn("evidence.required.pending", codes)

    def test_packet_manifest_sha256_mismatch_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            rows = pass_required(store)
            packet = store.base / "packet"
            packet.mkdir()
            required = [r for r in rows if (r.get("required") or "") == "必交"]
            manifest = []
            for index, row in enumerate(required, start=1):
                name = f"{index:02d}-material.txt"
                (packet / name).write_text(f"evidence {row['evidence_id']}\n", encoding="utf-8")
                manifest.append(
                    {
                        "evidence_id": row["evidence_id"],
                        "packet_path": name,
                        "sha256": "0" * 64,
                        "size_bytes": str((packet / name).stat().st_size),
                    }
                )
            write_csv(
                packet / "manifest.csv",
                ["evidence_id", "packet_path", "sha256", "size_bytes"],
                manifest,
            )
            result = preflight(store, packet=packet)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("packet.sha256.mismatch", codes)

    def test_packet_path_traversal_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            pass_required(store)
            packet = store.base / "packet"
            packet.mkdir()
            outside = store.base / "outside.txt"
            outside.write_text("x", encoding="utf-8")
            digest = hashlib.sha256(b"x").hexdigest()
            write_csv(
                packet / "manifest.csv",
                ["evidence_id", "packet_path", "sha256", "size_bytes"],
                [
                    {
                        "evidence_id": "C-01",
                        "packet_path": "../outside.txt",
                        "sha256": digest,
                        "size_bytes": "1",
                    }
                ],
            )
            result = preflight(store, packet=packet)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("packet.path.invalid", codes)

    def test_packet_missing_required_evidence_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = prepared(tmp)
            pass_required(store)
            packet = store.base / "packet"
            packet.mkdir()
            name = "one.txt"
            (packet / name).write_text("x", encoding="utf-8")
            digest = hashlib.sha256(b"x").hexdigest()
            write_csv(
                packet / "manifest.csv",
                ["evidence_id", "packet_path", "sha256", "size_bytes"],
                [
                    {
                        "evidence_id": "C-01",
                        "packet_path": name,
                        "sha256": digest,
                        "size_bytes": "1",
                    }
                ],
            )
            result = preflight(store, packet=packet)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("packet.required.missing", codes)


if __name__ == "__main__":
    unittest.main()
