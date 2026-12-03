import tempfile
import unittest
from pathlib import Path

from anxiaobei.diagnosis import apply_diagnosis
from anxiaobei.evidence import init_evidence
from anxiaobei.review import review_materials
from tests.test_case import make_case


def prepare_case(tmp: str):
    store = make_case(Path(tmp))
    apply_diagnosis(store)
    init_evidence(store)
    store.fact_set("credit_code", "91330100MA2ABCDE12", source="营业执照")
    store.fact_set("domain", "demo.example.com", source="ICP")
    store.fact_set("icp_number", "浙ICP备2026000001号", source="ICP")
    store.fact_set("app_package", "com.example.demo", source="App备案")
    store.fact_set("model_name", "云枢YS-3", source="模型备案证明")
    store.fact_set("model_filing_number", "网信备33010000000000001号", source="备案系统")
    store.fact_set("safety_officer", "陈默", source="任命文件")
    materials = store.base / "materials"
    materials.mkdir()
    return store, materials


class ReviewTests(unittest.TestCase):
    def test_consistent_materials_have_no_blockers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, materials = prepare_case(tmp)
            (materials / "备案表.md").write_text(
                """# 生成式人工智能服务登记表

主体名称：杭州测试科技有限公司
统一社会信用代码：91330100MA2ABCDE12
产品名称：测试产品
域名：demo.example.com
ICP 备案号：浙ICP备2026000001号
App包名：com.example.demo
模型名称：云枢YS-3
模型备案号：网信备33010000000000001号
算法安全责任人：陈默
""",
                encoding="utf-8",
            )
            result = review_materials(store, materials)
            self.assertEqual(result["summary"]["blockers"], 0)
            self.assertEqual(result["summary"]["parsed"], 1)

    def test_placeholder_and_mismatch_are_blockers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, materials = prepare_case(tmp)
            (materials / "报告.md").write_text(
                """# 安全评估报告

主体名称：杭州测试科技有限公司
产品名称：测试产品Pro
联系人：待补充
""",
                encoding="utf-8",
            )
            result = review_materials(store, materials)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("doc.placeholder", codes)
            self.assertIn("fact.mismatch", codes)
            self.assertGreater(result["summary"]["blockers"], 0)

    def test_unknown_evidence_reference_is_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, materials = prepare_case(tmp)
            (materials / "说明.md").write_text(
                "本报告引用 G-99 作为证据。\n", encoding="utf-8"
            )
            result = review_materials(store, materials)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("evidence.ref.unknown", codes)

    def test_docx_text_is_parsed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, materials = prepare_case(tmp)
            import zipfile

            docx = materials / "登记表.docx"
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr(
                    "word/document.xml",
                    """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>主体名称：杭州测试科技有限公司</w:t></w:r></w:p></w:body>
</w:document>""",
                )
            result = review_materials(store, materials)
            self.assertEqual(result["summary"]["parsed"], 1)
            self.assertIn("登记表.docx", result["files"][0]["path"])

    def test_unreadable_extension_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, materials = prepare_case(tmp)
            (materials / "截图.png").write_bytes(b"\x89PNG\r\n")
            result = review_materials(store, materials)
            codes = [issue["code"] for issue in result["issues"]]
            self.assertIn("doc.unreadable", codes)


if __name__ == "__main__":
    unittest.main()
