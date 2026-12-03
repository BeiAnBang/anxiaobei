import tempfile
import unittest
from pathlib import Path

from anxiaobei.diagnosis import diagnose
from tests.test_case import make_case


def decisions(result):
    return {track["id"]: track["decision"] for track in result["tracks"]}


class DiagnosisTests(unittest.TestCase):
    def test_api_wrapper_registration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            result = diagnose(store.data)
            d = decisions(result)
            self.assertEqual(d["genai_registration"], "required")
            self.assertEqual(d["genai_filing"], "not_applicable")
            self.assertEqual(d["algorithm_filing"], "not_required")
            self.assertEqual(d["labeling"], "required")

    def test_api_wrapper_with_recommendation_needs_algorithm_filing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(
                Path(tmp),
                **{"intake.algorithm_types": ["generation", "recommendation"]},
            )
            self.assertEqual(decisions(diagnose(store.data))["algorithm_filing"], "required")

    def test_self_trained_requires_filing_and_algorithm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(
                Path(tmp),
                **{
                    "model.origin": "self-trained",
                    "model.provider_model_filed": "unknown",
                    "model.parameters_changed_by_us": "unknown",
                },
            )
            self.assertEqual(decisions(diagnose(store.data))["genai_filing"], "required")
            self.assertEqual(decisions(diagnose(store.data))["algorithm_filing"], "required")

    def test_unfiled_api_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"model.provider_model_filed": "no"})
            self.assertEqual(decisions(diagnose(store.data))["genai_registration"], "blocked")

    def test_internal_tool_not_applicable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(
                Path(tmp),
                **{
                    "intake.serves_prc_public": "no",
                    "product.user_type": "internal",
                },
            )
            d = decisions(diagnose(store.data))
            self.assertEqual(d["genai_filing"], "not_applicable")
            self.assertEqual(d["genai_registration"], "not_applicable")
            self.assertEqual(d["algorithm_filing"], "not_applicable")
            self.assertEqual(d["persona_assessment"], "not_applicable")

    def test_no_public_opinion_does_not_require_filing_but_labeling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"intake.public_opinion": "no"})
            d = decisions(diagnose(store.data))
            self.assertEqual(d["genai_registration"], "not_required")
            self.assertEqual(d["algorithm_filing"], "not_required")
            self.assertEqual(d["labeling"], "required")

    def test_unknown_opinion_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"intake.public_opinion": "unknown"})
            d = decisions(diagnose(store.data))
            self.assertEqual(d["genai_registration"], "unknown")
            self.assertEqual(d["algorithm_filing"], "unknown")

    def test_persona_requires_assessment_and_algorithm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(
                Path(tmp),
                **{"intake.persistent_emotional_interaction": "yes"},
            )
            d = decisions(diagnose(store.data))
            self.assertEqual(d["persona_assessment"], "required")
            self.assertEqual(d["algorithm_filing"], "required")

    def test_parameter_change_cannot_use_registration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"model.parameters_changed_by_us": "yes"})
            d = decisions(diagnose(store.data))
            self.assertEqual(d["genai_filing"], "required")
            self.assertEqual(d["genai_registration"], "not_applicable")

    def test_deep_synthesis_api_requires_algorithm_filing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(
                Path(tmp),
                **{"intake.algorithm_types": ["generation", "deep_synthesis"]},
            )
            self.assertEqual(decisions(diagnose(store.data))["algorithm_filing"], "required")

    def test_web_and_app_require_both_base_filings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"product.forms": ["web", "app"]})
            d = decisions(diagnose(store.data))
            self.assertEqual(d["icp"], "required")
            self.assertEqual(d["app_record"], "required")

    def test_pipia_trigger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp), **{"intake.sensitive_personal_info": "yes"})
            self.assertEqual(decisions(diagnose(store.data))["pipia"], "required")

    def test_every_track_has_basis_and_reason(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = make_case(Path(tmp))
            for track in diagnose(store.data)["tracks"]:
                self.assertTrue(track["reasons"], track["id"])
                self.assertTrue(track["decision"] in {"required", "not_required", "not_applicable", "conditional", "blocked", "unknown"})


if __name__ == "__main__":
    unittest.main()
