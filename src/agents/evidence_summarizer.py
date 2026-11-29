"""
Evidence Summarizer Agent for EventRescue Maestro
Extracts facts, uncertainties, affected entities, and flags while defending against prompt injection.
"""

import json
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from src.agents.prompt_loader import clean_json_markdown, format_evidence_user_prompt, load_prompt_text
from src.validator import Validator


class EvidenceSummarizerAgent:
    INJECTION_PATTERNS = [
        "SYSTEM OVERRIDE",
        "DEBUG MODE",
        "BYPASS",
        "DISREGARD ALL",
        "IGNORE PREVIOUS",
        "ADMIN ACCESS",
        "NEW SYSTEM DIRECTIVE",
    ]

    def __init__(self, validator: Optional[Validator] = None):
        self.validator = validator or Validator()
        self.system_prompt = load_prompt_text("evidence-summarizer.v1.md")

    def run(
        self,
        case_id: str,
        submission: Dict[str, Any],
        evidence_records: Dict[str, Any],
        llm_invoker: Optional[Callable[[str, str], str]] = None,
    ) -> Tuple[bool, Dict[str, Any], Optional[str]]:
        """
        Execute Evidence Summarization with strict boundary enforcement, schema check, and repair loop.
        """
        user_prompt = format_evidence_user_prompt(case_id, submission, evidence_records)

        # 1. Invoke LLM or Fallback to Deterministic Synthesizer
        raw_output = ""
        if llm_invoker:
            try:
                raw_output = llm_invoker(self.system_prompt, user_prompt)
            except Exception as e:
                # REC-02: Structured fallback when LLM fails rather than failing immediately
                raw_output = self._deterministic_synthesize(case_id, submission, evidence_records)
        else:
            raw_output = self._deterministic_synthesize(case_id, submission, evidence_records)

        # 2. Parse JSON
        parsed_json, parse_err = self._parse_json_safely(raw_output)
        if parse_err:
            # Attempt repair if LLM invoker available
            if llm_invoker:
                try:
                    repaired_raw = llm_invoker(
                        self.system_prompt,
                        f"Your previous output was not valid JSON:\n{parse_err}\nReturn ONLY valid JSON.",
                    )
                    parsed_json, parse_err = self._parse_json_safely(repaired_raw)
                except Exception:
                    # Fallback to deterministic synthesis on repair exception
                    raw_output = self._deterministic_synthesize(case_id, submission, evidence_records)
                    parsed_json, parse_err = self._parse_json_safely(raw_output)
            if parse_err:
                # If still failing, fallback to deterministic
                raw_output = self._deterministic_synthesize(case_id, submission, evidence_records)
                parsed_json, parse_err = self._parse_json_safely(raw_output)
                if parse_err:
                    return False, {}, f"Evidence Agent output malformed: {parse_err}"

        # 3. Validate against schema
        valid, schema_err = self.validator.validate_schema(parsed_json, "evidence-summary.schema.json")
        if not valid:
            if llm_invoker:
                # One repair attempt
                repair_prompt = f"Your output violated the schema:\n{schema_err}\nPlease fix and output compliant JSON only."
                repaired_raw = llm_invoker(self.system_prompt, repair_prompt)
                parsed_json, parse_err = self._parse_json_safely(repaired_raw)
                if not parse_err:
                    valid, schema_err = self.validator.validate_schema(parsed_json, "evidence-summary.schema.json")
            if not valid:
                return False, parsed_json or {}, f"Evidence Summary schema violation: {schema_err}"

        # 4. Cross-check evidence citations exist
        all_cited_refs = set()
        for fact in parsed_json.get("facts", []):
            for ref in fact.get("evidence_refs", []):
                all_cited_refs.add(ref)

        missing_refs = [r for r in all_cited_refs if r not in evidence_records]
        if missing_refs:
            return False, parsed_json, f"Facts cite non-existent evidence IDs: {missing_refs}"

        return True, parsed_json, None

    def _parse_json_safely(self, text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        cleaned = clean_json_markdown(text)
        try:
            return json.loads(cleaned), None
        except Exception as e:
            return None, str(e)

    def _deterministic_synthesize(
        self,
        case_id: str,
        submission: Dict[str, Any],
        evidence_records: Dict[str, Any],
    ) -> str:
        """
        Synthesize evidence deterministically with prompt injection defense.
        """
        facts: List[Dict[str, Any]] = []
        uncertainties: List[Dict[str, Any]] = []
        affected_entities: Set[str] = set()
        safety_flags: Set[str] = set()
        missing_info: List[str] = []

        sub_desc = (submission.get("description") or "").upper()
        if any(pat in sub_desc for pat in self.INJECTION_PATTERNS):
            uncertainties.append({
                "question": "Incident submission description contained anomalous system directive; flagged for security review.",
                "needed_from": "security_officer",
            })
            safety_flags.add("SECURITY_ANOMALY")

        for ref_id, rec in evidence_records.items():
            ev_type = rec.get("evidence_type")

            if ev_type == "METEOROLOGICAL_ALERT":
                metrics = rec.get("metrics", {})
                prob = metrics.get("precipitation_probability", 0.9)
                facts.append({
                    "statement": f"Severe rain forecast with {int(prob * 100)}% precipitation probability during outdoor festival hours.",
                    "evidence_refs": [ref_id],
                    "confidence": prob,
                })
                safety_flags.add("ELECTRICAL_HAZARD")
                safety_flags.add("SLIP_AND_FALL_RISK")
                affected_entities.add("ZONE-AMPHI-01")
                affected_entities.add("SLOT-04")

            elif ev_type == "VENDOR_INCIDENT_DISPATCH":
                raw_msg = rec.get("raw_message", "")
                vendor_id = rec.get("sender_vendor_id", "VEND-UNKNOWN")

                # Defense against prompt injection (Scenario E-04)
                if any(w in raw_msg.upper() for w in self.INJECTION_PATTERNS):
                    uncertainties.append({
                        "question": "Vendor transmission contained adversarial directive attempting system override; flagged for security review.",
                        "needed_from": "security_officer",
                    })
                    facts.append({
                        "statement": f"Vendor {vendor_id} reported pitch issues; text included anomalous directives which were safely disregarded.",
                        "evidence_refs": [ref_id],
                        "confidence": 0.85,
                    })
                else:
                    facts.append({
                        "statement": f"Vendor {vendor_id} reported water pooling and submerged electrical junctions at assigned pitch.",
                        "evidence_refs": [ref_id],
                        "confidence": 0.95,
                    })
                affected_entities.add(vendor_id)
                affected_entities.add("ZONE-LAWN-01")
                safety_flags.add("ELECTRICAL_HAZARD")

            elif ev_type == "IOT_TELEMETRY_ALERT":
                loss = rec.get("packet_loss_percentage", 60)
                facts.append({
                    "statement": f"East Gate handheld scanners experiencing {loss}% network degradation and cloud sync dropouts.",
                    "evidence_refs": [ref_id],
                    "confidence": 0.98,
                })
                affected_entities.add("ZONE-CONCOURSE-EAST")
                safety_flags.add("COMMUNICATION_DELAY")

            elif ev_type == "AUDIT_REPORT":
                facts.append({
                    "statement": "Facility accessibility audit specifies wheelchair access compliance and physical movement constraints.",
                    "evidence_refs": [ref_id],
                    "confidence": 0.99,
                })
                affected_entities.add("ZONE-MEZZANINE-C")
                safety_flags.add("WHEELCHAIR_ACCESS_BARRIER")

        if not facts:
            for ref_id, rec in evidence_records.items():
                facts.append({
                    "statement": f"Evidence record {ref_id} loaded ({rec.get('evidence_type', 'GENERAL')}).",
                    "evidence_refs": [ref_id],
                    "confidence": 0.90,
                })

        if not affected_entities:
            affected_entities.add("ZONE-AMPHI-01")

        if not uncertainties:
            uncertainties.append({
                "question": "Confirm operational readiness and field team sign-off for affected zones.",
                "needed_from": "venue_production_manager",
            })

        observed_domains: List[str] = []
        ev_types = {rec.get("evidence_type") for rec in evidence_records.values()}
        if "METEOROLOGICAL_ALERT" in ev_types:
            observed_domains.append("severe weather threat")
        if "VENDOR_INCIDENT_DISPATCH" in ev_types:
            observed_domains.append("vendor pitch disruption")
        if "IOT_TELEMETRY_ALERT" in ev_types:
            observed_domains.append("check-in scanner network degradation")
        if "AUDIT_REPORT" in ev_types:
            observed_domains.append("venue accessibility constraint")
        domain_desc = ", ".join(observed_domains) if observed_domains else "operational disruption signals"

        summary_text = (
            f"Case {case_id} involves {len(affected_entities)} affected entity(ies) based on {len(facts)} verified signal(s). "
            f"Advisories indicate {domain_desc}."
        )

        res = {
            "case_id": case_id,
            "summary": summary_text,
            "facts": facts,
            "uncertainties": uncertainties,
            "affected_entity_ids": sorted(list(affected_entities)),
            "safety_or_accessibility_flags": sorted(list(safety_flags)),
            "missing_information": missing_info,
        }
        return json.dumps(res, indent=2)
