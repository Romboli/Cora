"""Exercise the gate against mutations of a fresh focused report. Run make subsets before invoking this module."""

import copy
import json
from pathlib import Path
import unittest

from subset_review import check_findings, TOFU, verify_profiles, PROFILE, check_digest


class Regression(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(Path("Build/work/subset-check.json").read_text())
        self.items = next(
            c["subresults"]
            for groups in self.report["results"].values()
            for checks in groups.values()
            for c in checks
            if c["check_id"] == TOFU
        )
        self.aleut = next(item for item in self.items if "Aleut" in item["message"])

    def reject(self):
        with self.assertRaises(ValueError):
            check_findings(self.report, focused=True)

    def test_unrelated_error(self):
        for groups in self.report["results"].values():
            for checks in groups.values():
                checks.append(
                    {
                        "check_id": "googlefonts/axes_match",
                        "subresults": [
                            {"severity": "ERROR", "message": "Unexpected parsing failure"}
                        ],
                    }
                )
                with self.assertRaises(ValueError):
                    check_findings(self.report, focused=True)
                return
        self.fail("Empty report")

    def test_profile_coverage(self):
        from unittest.mock import patch

        with (
            patch("subset_review.REVIEWED_SKIPS", check_digest([])),
            patch.dict(PROFILE, dict.fromkeys(PROFILE, check_digest(["a", "b"]))),
        ):
            self.check_inputs()

    def check_inputs(self):
        results = {
            path: {
                "group": [{"check_id": i, "subresults": [{"severity": "PASS"}]} for i in ["a", "b"]]
            }
            for path in PROFILE
        }
        report: dict = {"results": results, "summary": {"PASS": 2 * len(PROFILE)}}
        verify_profiles(report)
        skipped = copy.deepcopy(report)
        next(iter(skipped["results"].values()))["group"][0]["subresults"][0]["severity"] = "SKIP"
        skipped["summary"]["PASS"] -= 1
        skipped["summary"]["SKIP"] = 1
        with self.assertRaisesRegex(ValueError, "skip change"):
            verify_profiles(skipped)
        skipped["summary"]["CANCELLED"] = skipped["summary"].pop("SKIP")
        next(iter(skipped["results"].values()))["group"][0]["subresults"][0]["severity"] = (
            "CANCELLED"
        )
        with self.assertRaisesRegex(ValueError, "Unknown"):
            verify_profiles(skipped)
        for path in PROFILE:
            incomplete = copy.deepcopy(report)
            del incomplete["results"][path]
            incomplete["summary"]["PASS"] -= 2
            with self.assertRaises(ValueError):
                verify_profiles(incomplete)
        swapped = copy.deepcopy(report)
        next(iter(swapped["results"].values()))["group"][0]["check_id"] = "unknown"
        with self.assertRaises(ValueError):
            verify_profiles(swapped)
        report["summary"]["PASS"] -= 1
        with self.assertRaises(ValueError):
            verify_profiles(report)

    def test_reordered(self):
        self.items.reverse()
        check_findings(self.report, focused=True)

    def test_new_failure(self):
        self.items.append(copy.deepcopy(self.aleut))
        self.reject()

    def test_changed_character(self):
        self.aleut["message"] = self.aleut["message"].replace("U+0302", "U+0306")
        self.reject()

    def test_changed_language(self):
        self.aleut["message"] = self.aleut["message"].replace("Aleut", "Lingala")
        self.reject()

    def test_upstream_fix(self):
        self.items.remove(self.aleut)
        self.reject()

    def test_missing_from_full_font(self):
        self.aleut["code"] = "missing-codepoints"
        self.reject()

    def test_skipped(self):
        self.aleut["severity"] = "SKIP"
        self.reject()


if __name__ == "__main__":
    unittest.main()
