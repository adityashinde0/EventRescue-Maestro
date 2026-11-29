"""
Comprehensive Frontend and Backend Verification Script for EventRescue Maestro
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

def audit_frontend():
    print("=" * 60)
    print("1. FRONTEND VERIFICATION (HTML, CSS, JS Integrity)")
    print("=" * 60)
    
    with open("web/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    with open("web/styles.css", "r", encoding="utf-8") as f:
        css = f.read()

    with open("web/app.js", "r", encoding="utf-8") as f:
        js = f.read()

    # Extract all IDs from HTML
    html_ids = set(re.findall(r'id=["\']([^"\']+)["\']', html))
    
    # Extract all getElementById calls from JS
    js_ids = set(re.findall(r'getElementById\(["\']([^"\']+)["\']\)', js))
    
    print(f"  [OK] HTML contains {len(html_ids)} unique element IDs.")
    print(f"  [OK] JS queries {len(js_ids)} unique element IDs.")

    # Filter out dynamically created IDs
    dynamic_prefixes = ('step-row-', 'sig-title-', 'sig-text-', 'sig-sev-')
    static_js_ids = {i for i in js_ids if not any(i.startswith(p) for p in dynamic_prefixes) and i != 'app-toast'}

    missing_in_html = static_js_ids - html_ids
    if missing_in_html:
        print(f"  [FAIL] Missing DOM IDs in index.html: {missing_in_html}")
        return False
    else:
        print("  [OK] 100% of static DOM IDs in web/app.js exist in web/index.html.")

    # Check key dynamic IDs exist in HTML
    for i in range(1, 4):
        assert f"sig-title-{i}" in html_ids, f"sig-title-{i} missing"
        assert f"sig-text-{i}" in html_ids, f"sig-text-{i} missing"
        assert f"sig-sev-{i}" in html_ids, f"sig-sev-{i} missing"
    print("  [OK] All dynamic signal card IDs (1-3) exist in web/index.html.")

    # Verify scenario keys in app.js vs dropdown in HTML
    js_scenarios = set(re.findall(r'"(E-\d+)":\s*\{', js))
    html_options = set(re.findall(r'value=["\'](E-\d+)["\']', html))
    print(f"  [OK] JS Scenarios defined: {sorted(js_scenarios)}")
    print(f"  [OK] HTML Dropdown options: {sorted(html_options)}")
    assert js_scenarios == html_options, f"Mismatch in scenarios: {js_scenarios ^ html_options}"
    print("  [OK] Scenario keys perfectly match between JS engine and HTML selector.")

    # Check CSS class coverage for key layout elements
    key_classes = [
        ".app-shell", ".navbar", ".sidebar", ".main-content",
        ".incident-banner", ".signals-grid", ".signal-card",
        ".recovery-plan-card", ".timeline-container", ".timeline-step",
        ".decision-card", ".system-status-card", ".btn-decision-primary"
    ]
    for cls in key_classes:
        assert cls in css, f"Class {cls} missing from styles.css"
    print(f"  [OK] All {len(key_classes)} primary structural CSS classes verified.")
    print("  FRONTEND INTEGRITY CHECK PASSED!\n")
    return True

def audit_backend():
    print("=" * 60)
    print("2. BACKEND & INTEGRATION TEST VERIFICATION")
    print("=" * 60)
    py_cmd = Path(sys.executable).name

    # 1. Unittest discovery
    print(f"Running: {py_cmd} -m unittest discover tests ...")
    res1 = subprocess.run([sys.executable, "-m", "unittest", "discover", "tests"], capture_output=True, text=True)
    if res1.stdout:
        print(res1.stdout)
    if res1.stderr:
        print(res1.stderr)
    if res1.returncode != 0:
        print("  [FAIL] Unit tests failed!")
        return False
    print("  [OK] All unit tests passed.")

    # 2. Schema contracts
    print(f"\nRunning: {py_cmd} scripts/verify_phase1_contracts.py ...")
    res2 = subprocess.run([sys.executable, "scripts/verify_phase1_contracts.py"], capture_output=True, text=True)
    if "ALL PHASE 1 CONTRACTS AND DATA INTEGRITY CHECKS PASSED SUCCESSFULLY!" not in res2.stdout or res2.returncode != 0:
        print("  [FAIL] Contracts verification failed!")
        print(res2.stdout)
        if res2.stderr:
            print(res2.stderr)
        return False
    results_match = re.search(r"RESULTS:\s*(\d+/\d+)\s*checks passed\.", res2.stdout)
    checks_summary = results_match.group(1) if results_match else "all"
    print(f"  [OK] {checks_summary} schema and fixture contracts passed.")

    # 3. Scenario runner (write post-mortem artifacts to temp dir to keep repo clean)
    print(f"\nRunning: {py_cmd} scripts/run_event_rescue.py --all ...")
    with tempfile.TemporaryDirectory() as tmp_reports_dir:
        res3 = subprocess.run(
            [sys.executable, "scripts/run_event_rescue.py", "--all", "--reports-dir", tmp_reports_dir],
            capture_output=True,
            text=True,
        )
    if "EVALUATION MATRIX SUMMARY RESULTS" not in res3.stdout or "❌ FAILED" in res3.stdout or res3.returncode != 0:
        print("  [FAIL] Scenario evaluation matrix reported failures!")
        print(res3.stdout)
        if res3.stderr:
            print(res3.stderr)
        return False
    print("  [OK] All evaluation scenarios (E-01 through E-12) passed.")
    print("  BACKEND VERIFICATION PASSED!\n")
    return True

if __name__ == "__main__":
    fe_ok = audit_frontend()
    be_ok = audit_backend()
    if fe_ok and be_ok:
        print("=" * 60)
        print("🎉 ALL CHECKS PASSED! FRONTEND AND BACKEND 100% OPERATIONAL.")
        print("=" * 60)
        sys.exit(0)
    else:
        sys.exit(1)
