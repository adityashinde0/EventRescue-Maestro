"""
Validates all 12 scenario definitions in web/app.js for schema compliance and referential integrity.
"""
from pathlib import Path
import re
from typing import Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent


def extract_scenario_blocks(scenarios_str: str) -> Dict[str, str]:
    """Extract individual top-level scenario blocks keyed by 'E-01'..'E-12' using balanced brace scanning."""
    blocks: Dict[str, str] = {}
    for match in re.finditer(r'"(E-\d{2})"\s*:\s*\{', scenarios_str):
        key = match.group(1)
        start_brace = match.end() - 1
        depth = 0
        i = start_brace
        n = len(scenarios_str)
        in_str: Optional[str] = None
        in_line_comment = False
        in_block_comment = False

        while i < n:
            ch = scenarios_str[i]
            nxt = scenarios_str[i + 1] if i + 1 < n else ""

            if in_line_comment:
                if ch == "\n":
                    in_line_comment = False
                i += 1
                continue

            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue

            if in_str is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue

            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 2
                continue
            if ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue
            if ch in ('"', "'", "`"):
                in_str = ch
                i += 1
                continue

            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    blocks[key] = scenarios_str[start_brace : i + 1]
                    break
            i += 1

    return blocks


def verify_scenarios(app_js_path: Optional[Path] = None, content_override: Optional[str] = None):
    print("=" * 60)
    print("VALIDATING ALL 12 SCENARIO DEFINITIONS IN WEB/APP.JS")
    print("=" * 60)

    if content_override is not None:
        content = content_override
    else:
        target_path = app_js_path or (ROOT_DIR / "web" / "app.js")
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()

    # Extract SCENARIOS object
    match = re.search(r"const SCENARIOS = (\{.*?\n\};)", content, re.DOTALL)
    assert match, "Could not find SCENARIOS object in web/app.js"
    scenarios_str = match.group(1).rstrip(";")

    blocks = extract_scenario_blocks(scenarios_str)
    scenario_keys = [f"E-{i:02d}" for i in range(1, 13)]

    required_props = [
        "code", "name", "caseId", "subId", "state", "statusBadge",
        "headline", "desc", "forecast", "signals", "timeline", "decision", "systemStatus",
    ]
    required_decision_props = [
        "optionName", "rationale", "capacityPass", "accessPass", "hash", "hashVerified", "evidenceSources",
    ]
    required_status_props = ["evText", "rulesText", "actionsText", "auditTime", "auditMsg"]

    for key in scenario_keys:
        assert key in blocks, f"Scenario {key} missing or unclosed in app.js"
        block = blocks[key]
        print(f"  [OK] Scenario {key} detected in repository.")
        assert re.search(rf'\bcode\s*:\s*["\']{re.escape(key)}["\']', block), f"Scenario {key} has mismatched code property"

        for prop in required_props:
            assert re.search(rf"\b{prop}\s*:", block), f"Property {prop} missing from {key}"
        for prop in required_decision_props:
            assert re.search(rf"\b{prop}\s*:", block), f"Decision property {prop} missing from {key}"
        for prop in required_status_props:
            assert re.search(rf"\b{prop}\s*:", block), f"SystemStatus property {prop} missing from {key}"

    print("\n  [PASS] All 12 scenarios (E-01 through E-12) are fully structured and valid!")


if __name__ == "__main__":
    verify_scenarios()
