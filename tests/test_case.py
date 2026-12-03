import json
import tempfile
import unittest
from pathlib import Path

from anxiaobei.case import CaseStore, init_case
from anxiaobei.diagnosis import apply_diagnosis, diagnose, input_hash
from anxiaobei.util import AnxiaobeiError


def make_case(root: Path, **values) -> CaseStore:
    store = init_case(
        root / "case",
        name=values.get("name", "测试项目"),
        company=values.get("company", "杭州测试科技有限公司"),
        region=values.get("region", "浙江"),
        product=values.get("product", "测试产品"),
    )
    defaults = {
        "intake.serves_prc_public": "yes",
        "intake.public_opinion": "yes",
        "intake.has_generative_ai": "yes",
        "model.origin": "api",
        "model.provider_model_filed": "yes",
        "model.parameters_changed_by_us": "no",
        "intake.persistent_emotional_interaction": "no",
        "product.forms": ["web"],
        "product.user_type": "public",
        "intake.algorithm_types": ["generation"],
    }
    defaults.update(values)
    for key, value in defaults.items():
        if isinstance(value, list):
            value = ",".join(value)
        store.set(key, str(value))
    return store


class CaseTests(unittest.TestCase):
    def test_init_set_status_and_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            self.assertTrue((store.base / "case.json").exists())
            self.assertEqual(store.get("product.name"), "测试产品")
            result = apply_diagnosis(store)
            self.assertTrue((store.base / "diagnosis.json").exists())
            self.assertFalse(result["summary"]["required"] == 0)
            summary = store.status()
            self.assertTrue(summary["diagnosis"]["has_diagnosis"])
            self.assertFalse(summary["diagnosis"]["stale"])
            self.assertTrue(store.next_actions())
            old_hash = result["input_hash"]
            store.set("intake.public_opinion", "no")
            self.assertNotEqual(old_hash, input_hash(store.data))
            self.assertTrue(store.status()["diagnosis"]["stale"])

    def test_fact_set_syncs_case_field(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            store.fact_set("credit_code", "91330100MA2ABCDE12", source="营业执照")
            self.assertEqual(store.get("company.credit_code"), "91330100MA2ABCDE12")
            self.assertEqual(store.fact("credit_code")["value"], "91330100MA2ABCDE12")
            self.assertTrue(store.fact("credit_code")["confirmed"])

    def test_unknown_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            with self.assertRaises(AnxiaobeiError):
                store.set("intake.public_opnion", "yes")

    def test_force_init_preserves_materials_but_clears_generated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "case"
            store = make_case(Path(tmp))
            apply_diagnosis(store)
            (store.base / "materials").mkdir()
            (store.base / "materials" / "keep.md").write_text("材料", encoding="utf-8")
            (store.base / "review").mkdir()
            (store.base / "review" / "latest.md").write_text("旧审查", encoding="utf-8")
            fresh = init_case(root, name="新项目", force=True)
            self.assertEqual(fresh.get("project.name"), "新项目")
            self.assertTrue((root / "materials" / "keep.md").exists())
            self.assertFalse((root / "diagnosis.json").exists())
            self.assertFalse((root / "review").exists())

    def test_answers_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            answers = Path(tmp) / "answers.json"
            answers.write_text(
                json.dumps(
                    {
                        "intake": {"serves_prc_public": "no"},
                        "product": {"forms": ["app"], "user_type": "business"},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            store = init_case(Path(tmp) / "case", name="答案项目", answers=json.loads(answers.read_text()))
            self.assertEqual(store.get("intake.serves_prc_public"), "no")
            self.assertEqual(store.get("product.forms"), ["app"])


if __name__ == "__main__":
    unittest.main()
