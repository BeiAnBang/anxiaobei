import tempfile
import unittest
from pathlib import Path

from anxiaobei.attachments import attach_file, load_attachments
from anxiaobei.case import CaseStore
from anxiaobei.constants import EVIDENCE_HEADERS
from anxiaobei.diagnosis import apply_diagnosis
from anxiaobei.evidence import check_evidence, init_evidence, load_evidence
from anxiaobei.packet import build_packet
from anxiaobei.preflight import preflight
from anxiaobei.util import AnxiaobeiError, now_iso, save_json, write_csv
from tests.test_case import make_case


def ready_case(tmp: str) -> CaseStore:
    store = make_case(Path(tmp))
    apply_diagnosis(store)
    init_evidence(store)
    return store


class LifecycleTests(unittest.TestCase):
    def test_status_transition_is_logged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            event = store.set_status("review", reason="开始内部复核")
            self.assertTrue(event["changed"])
            self.assertEqual(store.data["status"], "review")
            timeline = store.timeline()
            self.assertEqual(timeline[-1]["to_status"], "review")
            self.assertIn("开始内部复核", timeline[-1]["summary"])

    def test_ready_requires_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            with self.assertRaises(AnxiaobeiError) as ctx:
                store.set_status("ready")
            self.assertIn("提交预检", str(ctx.exception))

    def test_force_requires_reason(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            with self.assertRaises(AnxiaobeiError):
                store.set_status("ready", force=True)
            store.set_status("ready", force=True, reason="负责人书面确认")
            self.assertEqual(store.data["status"], "ready")

    def test_blocked_preflight_prevents_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            save_json(store.base / "preflight/latest.json", {"result": "blocked"})
            with self.assertRaises(AnxiaobeiError):
                store.set_status("ready")

    def test_stale_preflight_prevents_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            save_json(
                store.base / "preflight/latest.json",
                {"result": "ready", "generated_at": "2020-01-01T00:00:00+08:00"},
            )
            with self.assertRaises(AnxiaobeiError) as ctx:
                store.set_status("ready")
            self.assertIn("重新预检", str(ctx.exception))

    def test_submitted_requires_ready_and_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            save_json(store.base / "preflight/latest.json", {"result": "ready", "generated_at": now_iso()})
            store.set_status("ready", reason="预检通过")
            store.set_status("submitted", reason="已递交属地网信办")
            self.assertEqual(store.data["status"], "submitted")

    def test_direct_status_set_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            with self.assertRaises(AnxiaobeiError):
                store.set("status", "ready")
            self.assertEqual(store.data["status"], "preparing")

    def test_automatic_status_does_not_leave_terminal_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            save_json(store.base / "preflight/latest.json", {"result": "ready", "generated_at": now_iso()})
            store.set_status("ready", reason="预检通过")
            store.set_status("submitted", reason="已提交")
            event = store.set_status(
                "preparing", reason="重新扫描", automatic=True
            )
            self.assertFalse(event["changed"])
            self.assertEqual(store.data["status"], "submitted")


class AttachmentTests(unittest.TestCase):
    def test_attach_copies_file_and_updates_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            source = Path(tmp) / "营业执照.txt"
            source.write_text("统一社会信用代码：91330100MA2ABCDE12\n", encoding="utf-8")

            result = attach_file(
                store,
                "C-01",
                source,
                version="V1",
                date="2026-12-01",
                reviewer="复核人",
            )
            self.assertEqual(result["status"], "待审")
            copied = store.base / result["path"]
            self.assertTrue(copied.is_file())
            self.assertEqual(copied.read_bytes(), source.read_bytes())
            self.assertEqual(result["sha256"], load_attachments(store)["C-01"]["sha256"])

            _, rows = load_evidence(store.base / "evidence.csv")
            row = next(item for item in rows if item["evidence_id"] == "C-01")
            self.assertEqual(row["file_name"], result["path"])
            self.assertEqual(row["version"], "V1")
            self.assertEqual(row["date"], "2026-12-01")

            check = check_evidence(store)
            self.assertEqual(
                [i for i in check["issues"] if i["code"].startswith("evidence.attachment")],
                [],
            )

    def test_tampered_attachment_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            source = Path(tmp) / "材料.txt"
            source.write_text("原始内容", encoding="utf-8")
            result = attach_file(store, "C-01", source)
            copied = store.base / result["path"]
            copied.write_text("被替换的内容", encoding="utf-8")

            check = check_evidence(store)
            codes = [issue["code"] for issue in check["issues"]]
            self.assertIn("evidence.attachment.sha256", codes)

    def test_attach_rejects_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            source = Path(tmp) / "空文件.txt"
            source.write_text("", encoding="utf-8")
            with self.assertRaises(AnxiaobeiError):
                attach_file(store, "C-01", source)


class PacketTests(unittest.TestCase):
    def _minimal_case(self, tmp: str):
        store = ready_case(tmp)
        row = {
            "evidence_id": "C-01",
            "track": "COMMON",
            "material": "营业执照",
            "required": "必交",
            "owner": "法务",
            "file_name": "",
            "version": "V1",
            "date": "2026-12-01",
            "status": "通过",
            "reviewer": "复核人",
            "notes": "",
        }
        write_csv(store.base / "evidence.csv", EVIDENCE_HEADERS, [row])
        source = Path(tmp) / "营业执照.txt"
        source.write_text("营业执照复印件\n", encoding="utf-8")
        attach_file(store, "C-01", source)
        return store, source

    def test_build_packet_uses_attachment_and_writes_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, source = self._minimal_case(tmp)
            output = store.base / "packet"
            result = build_packet(
                store.base / "evidence.csv",
                None,
                output,
                case_base=store.base,
                attachments=load_attachments(store),
                strict=True,
            )
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["files"], 1)
            manifest = output / "manifest.csv"
            self.assertTrue(manifest.exists())
            text = manifest.read_text(encoding="utf-8")
            self.assertIn("C-01", text)
            packet_file = output / result["planned"][0]["packet_path"]
            self.assertTrue(packet_file.is_file())
            self.assertEqual(packet_file.read_bytes(), source.read_bytes())
            self.assertTrue((output / "00-封面与目录" / "材料总目录.md").exists())

    def test_missing_source_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            row = {
                "evidence_id": "C-01",
                "track": "COMMON",
                "material": "营业执照",
                "required": "必交",
                "owner": "",
                "file_name": "不存在.pdf",
                "version": "V1",
                "date": "2026-12-01",
                "status": "通过",
                "reviewer": "复核人",
                "notes": "",
            }
            write_csv(store.base / "evidence.csv", EVIDENCE_HEADERS, [row])
            result = build_packet(
                store.base / "evidence.csv",
                None,
                store.base / "packet",
                case_base=store.base,
                attachments={},
                strict=True,
            )
            self.assertTrue(result["errors"])
            self.assertIn("未找到文件", result["errors"][0])

    def test_empty_packet_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ready_case(tmp)
            result = build_packet(
                store.base / "evidence.csv",
                None,
                store.base / "packet",
                case_base=store.base,
                attachments={},
            )
            self.assertTrue(result["errors"])
            self.assertIn("没有可收录的文件", result["errors"][0])

    def test_packet_build_is_followed_by_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, _ = self._minimal_case(tmp)
            output = store.base / "packet"
            result = build_packet(
                store.base / "evidence.csv",
                None,
                output,
                case_base=store.base,
                attachments=load_attachments(store),
                strict=True,
            )
            self.assertEqual(result["errors"], [])
            from anxiaobei.cli import _record_preflight

            preflight_result = preflight(store, packet=output)
            _record_preflight(store, preflight_result)
            expected = "preparing" if preflight_result["result"] == "blocked" else "ready"
            self.assertEqual(store.data["status"], expected)
            self.assertTrue(
                any(event.get("type") == "preflight" for event in store.timeline())
            )


if __name__ == "__main__":
    unittest.main()
