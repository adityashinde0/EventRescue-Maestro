"""
Regression Tests for Verification Scripts in scripts/
"""

from pathlib import Path
import re
import unittest

from scripts import verify_all_scenarios_frontend
from scripts import verify_phase1_contracts
from scripts import verify_web_live_cdp

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestVerificationScripts(unittest.TestCase):
    def test_verify_all_scenarios_frontend_passes_on_real_app_js(self):
        verify_all_scenarios_frontend.verify_scenarios()

    def test_verify_all_scenarios_frontend_detects_single_scenario_missing_property(self):
        app_js = (ROOT_DIR / "web" / "app.js").read_text(encoding="utf-8")
        # Remove 'forecast:' ONLY from E-07 block to verify per-scenario checking catches it
        e07_match = re.search(r'("E-07"\s*:\s*\{.*?)(\n\s*"E-08"\s*:)', app_js, re.DOTALL)
        self.assertIsNotNone(e07_match)
        broken_e07 = re.sub(r"\bforecast\s*:\s*[^,\n]+,", "", e07_match.group(1), count=1)
        mutated_js = app_js[: e07_match.start(1)] + broken_e07 + app_js[e07_match.start(1) + len(e07_match.group(1)) :]

        with self.assertRaises(AssertionError) as ctx:
            verify_all_scenarios_frontend.verify_scenarios(content_override=mutated_js)
        self.assertIn("E-07", str(ctx.exception))
        self.assertIn("forecast", str(ctx.exception))

    def test_verify_web_live_cdp_self_test(self):
        verify_web_live_cdp.run_self_test()

    def test_verify_phase1_contracts_passes(self):
        rc = verify_phase1_contracts.run_verification()
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
