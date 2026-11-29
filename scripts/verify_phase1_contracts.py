#!/usr/bin/env python3
"""
Phase 1 Contract and Data Integrity Verification Script
Validates all schemas, synthetic fixtures, and reference integrity.
"""

import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

ROOT_DIR = Path(__file__).resolve().parent.parent

def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def run_verification():
    print("=" * 70)
    print("EVENTRESCUE MAESTRO - PHASE 1 VERIFICATION")
    print("=" * 70)
    
    passed_checks = 0
    total_checks = 0

    # 1. Verify JSON syntax and Draft 2020-12 meta-schema validity of all contracts
    contracts_dir = ROOT_DIR / "contracts"
    print("\n[1] Checking JSON Schemas in contracts/ ...")
    schema_files = sorted(contracts_dir.glob("*.json"))
    loaded_schemas = {}
    for sf in schema_files:
        total_checks += 1
        try:
            data = load_json(sf)
            assert "$schema" in data or "type" in data or "properties" in data
            Draft202012Validator.check_schema(data)
            loaded_schemas[sf.name] = data
            print(f"  [OK] {sf.name}")
            passed_checks += 1
        except Exception as e:
            print(f"  [FAIL] {sf.name}: {e}")

    # 2. Verify synthetic fixtures
    synthetic_dir = ROOT_DIR / "synthetic-data"
    print("\n[2] Checking Core Synthetic Fixtures ...")
    core_fixtures = ["events.json", "venue_zones.json", "schedule.json", "vendors.json"]
    loaded_fixtures = {}
    for cf in core_fixtures:
        total_checks += 1
        fpath = synthetic_dir / cf
        try:
            loaded_fixtures[cf] = load_json(fpath)
            print(f"  [OK] {cf} ({len(loaded_fixtures[cf])} records)")
            passed_checks += 1
        except Exception as e:
            print(f"  [FAIL] {cf}: {e}")

    # 3. Verify granular evidence fixtures
    evidence_dir = synthetic_dir / "evidence"
    print("\n[3] Checking Evidence Artifacts in synthetic-data/evidence/ ...")
    evidence_files = sorted(evidence_dir.glob("*.json"))
    loaded_evidence = {}
    for ef in evidence_files:
        total_checks += 1
        try:
            edata = load_json(ef)
            assert "evidence_id" in edata
            loaded_evidence[edata["evidence_id"]] = edata
            print(f"  [OK] {ef.name} -> ID: {edata['evidence_id']}")
            passed_checks += 1
        except Exception as e:
            print(f"  [FAIL] {ef.name}: {e}")

    # 4. Verify evaluation scenarios
    eval_path = ROOT_DIR / "evaluations" / "scenarios.json"
    print("\n[4] Checking Scenario Matrix in evaluations/ ...")
    total_checks += 1
    scenarios = []
    try:
        scenarios = load_json(eval_path)
        print(f"  [OK] evaluations/scenarios.json ({len(scenarios)} scenarios loaded)")
        passed_checks += 1
    except Exception as e:
        print(f"  [FAIL] evaluations/scenarios.json: {e}")

    # 5. Check Referential Integrity
    print("\n[5] Cross-Entity Referential Integrity Verification ...")
    
    # Zone IDs
    zone_ids = {z["zone_id"] for z in loaded_fixtures.get("venue_zones.json", [])}
    # Vendor IDs
    vendor_ids = {v["vendor_id"] for v in loaded_fixtures.get("vendors.json", [])}
    # Schedule Zone check
    for item in loaded_fixtures.get("schedule.json", []):
        total_checks += 1
        zid = item["zone_id"]
        if zid in zone_ids:
            passed_checks += 1
        else:
            print(f"  [FAIL] Schedule {item['schedule_item_id']} references unknown zone: {zid}")
            
        for vid in item.get("vendor_ids", []):
            total_checks += 1
            if vid in vendor_ids:
                passed_checks += 1
            else:
                print(f"  [FAIL] Schedule {item['schedule_item_id']} references unknown vendor: {vid}")

    # Vendor assigned zone check
    for vend in loaded_fixtures.get("vendors.json", []):
        total_checks += 1
        v_zid = vend["assigned_zone_id"]
        if v_zid in zone_ids:
            passed_checks += 1
        else:
            print(f"  [FAIL] Vendor {vend['vendor_id']} references unknown zone: {v_zid}")

    # Evidence Ref integrity & incident-submission schema validation from scenarios
    submission_validator = (
        Draft202012Validator(loaded_schemas["incident-submission.schema.json"])
        if "incident-submission.schema.json" in loaded_schemas
        else None
    )
    for sc in scenarios:
        if "input_submission" in sc:
            if submission_validator is not None:
                total_checks += 1
                try:
                    submission_validator.validate(sc["input_submission"])
                    passed_checks += 1
                except Exception as e:
                    print(f"  [FAIL] Scenario {sc['scenario_id']} input_submission schema invalid: {e}")

            for eref in sc["input_submission"].get("evidence_refs", []):
                total_checks += 1
                if eref in loaded_evidence:
                    passed_checks += 1
                else:
                    print(f"  [FAIL] Scenario {sc['scenario_id']} references missing evidence: {eref}")

    print("\n" + "=" * 70)
    print(f"RESULTS: {passed_checks}/{total_checks} checks passed.")
    print("=" * 70)

    if passed_checks == total_checks:
        print("ALL PHASE 1 CONTRACTS AND DATA INTEGRITY CHECKS PASSED SUCCESSFULLY!")
        return 0
    else:
        print("FAILURES DETECTED! Review output above.")
        return 1

if __name__ == "__main__":
    sys.exit(run_verification())
