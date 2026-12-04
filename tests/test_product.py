import tempfile
import unittest
from pathlib import Path

from anxiaobei.case import init_case
from anxiaobei.diagnosis import apply_diagnosis
from anxiaobei.evidence import init_evidence
from tests.test_case import make_case


class TaskTests(unittest.TestCase):
    def test_add_and_progress_task(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            task = store.add_task("约算法负责人访谈", priority="P1", owner="合规")
            self.assertEqual(task["status"], "open")
            self.assertEqual(task["source"], "manual")
            done = store.task_done(task["id"], "done")
            self.assertEqual(done["status"], "done")
            self.assertTrue(done.get("completed_at"))
            reopened = store.task_done(task["id"], "doing")
            self.assertEqual(reopened["status"], "doing")
            self.assertNotIn("completed_at", reopened)

    def test_auto_tasks_are_kept_when_adding_manual_task(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            apply_diagnosis(store)
            auto_count = len(store.tasks())
            store.add_task("准备内部立项", priority="P2")
            self.assertEqual(len(store.tasks()), auto_count + 1)

    def test_manual_task_ids_do_not_collide_with_generated_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            manual = store.add_task("先做内部访谈", priority="P1")
            apply_diagnosis(store)
            ids = [task["id"] for task in store.tasks()]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertIn(manual["id"], ids)
            self.assertGreater(len(ids), 1)


class DashboardTests(unittest.TestCase):
    def test_dashboard_is_self_contained_and_escaped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = init_case(
                Path(tmp) / "case",
                name="<script>alert(1)</script>",
                company="测试科技有限公司",
                product="测试产品",
            )
            apply_diagnosis(store)
            init_evidence(store)
            from anxiaobei.dashboard import write_dashboard

            path = write_dashboard(store)
            text = path.read_text(encoding="utf-8")
            self.assertIn("案小备案件看板", text)
            self.assertIn("判型路径", text)
            self.assertNotIn("<script>alert(1)</script>", text)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", text)
            self.assertNotIn("/Users/", text)
            self.assertIn("不保证审核通过", text)


class PortfolioTests(unittest.TestCase):
    def test_collect_and_render_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_case(root)
            second = init_case(root / "second", name="第二个案件", company="第二家公司")
            apply_diagnosis(second)
            from anxiaobei.portfolio import collect_cases, render_cases

            rows = collect_cases(root)
            self.assertEqual(len(rows), 2)
            text = render_cases(rows, root)
            self.assertIn("案件总览", text)
            self.assertIn("第二个案件", text)

    def test_broken_case_does_not_break_portfolio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_case(root)
            broken = root / "broken"
            broken.mkdir()
            (broken / "case.json").write_text("{", encoding="utf-8")
            from anxiaobei.portfolio import collect_cases

            rows = collect_cases(root)
            self.assertEqual(len(rows), 2)
            self.assertTrue(any(row.get("error") for row in rows))


class DoctorTests(unittest.TestCase):
    def test_doctor_reports_environment_and_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            apply_diagnosis(store)
            from anxiaobei.doctor import render_doctor, run_doctor

            result = run_doctor(store.base)
            self.assertTrue(result["ok"])
            self.assertEqual(result["summary"]["fail"], 0)
            names = [item["name"] for item in result["checks"]]
            self.assertIn("证据模板", names)
            self.assertIn("案件", names)
            self.assertIn("环境诊断", render_doctor(result))


class PackageDataTests(unittest.TestCase):
    def test_packaged_templates_match_repository_templates(self) -> None:
        root = Path(__file__).resolve().parent.parent
        pairs = {
            "references/templates/evidence-index.csv": "anxiaobei/data/evidence-index.csv",
            "references/templates/claims-template.csv": "anxiaobei/data/claims-template.csv",
            "references/laws/local-authorities.csv": "anxiaobei/data/local-authorities.csv",
        }
        for canonical, packaged in pairs.items():
            self.assertEqual(
                (root / canonical).read_bytes(),
                (root / packaged).read_bytes(),
                f"{packaged} 与 {canonical} 不一致；运行 scripts/sync_package_data.py",
            )


if __name__ == "__main__":
    unittest.main()
