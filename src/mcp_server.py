#!/usr/bin/env python3
"""
UiPath Model Context Protocol (MCP) Server for EventRescue Maestro
Exposes deterministic safety gates, resource locks, and verification tools to UiPath Agent Gateway and AI agents.
Complies with MCP JSON-RPC 2.0 stdio specification.
"""

import json
import os
import sys
from typing import Any, Dict, List, Optional

# Ensure project root is importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.validator import Validator
from src.approval_gate import ApprovalGate
from src.resource_lock_manager import ResourceLockManager

VALIDATOR = Validator()
APPROVAL_GATE = ApprovalGate()
LOCK_MANAGER = ResourceLockManager()

TOOLS_MANIFEST = [
    {
        "name": "validate_plan_feasibility",
        "description": "Deterministic safety gate: Checks proposed actions against physical venue capacity, ADA step-free accessibility, cumulative schedule collision, 3-phase power compatibility, and DAG acyclicity.",
        "inputSchema": {
            "type": "object",
            "required": ["plan", "venue_zones", "schedule_items"],
            "properties": {
                "plan": {"type": "object", "description": "Candidate recovery plan containing options and actions."},
                "venue_zones": {"type": "object", "description": "Venue zones registry dictionary."},
                "schedule_items": {"type": "object", "description": "Master event schedule dictionary."},
                "vendors": {"type": "object", "description": "Optional registered vendors dictionary."}
            }
        }
    },
    {
        "name": "check_evidence_freshness",
        "description": "Checks whether an incoming telemetry or weather signal artifact timestamp is within two-sided freshness limits (not expired and not future-dated).",
        "inputSchema": {
            "type": "object",
            "required": ["evidence_record"],
            "properties": {
                "evidence_record": {"type": "object", "description": "Evidence artifact containing published_at / timestamp."},
                "max_age_hours": {"type": "number", "default": 24.0, "description": "Maximum allowed age in hours."}
            }
        }
    },
    {
        "name": "acquire_zone_reservation",
        "description": "Attempts to acquire an exclusive operational reservation lock on a venue zone for an interval, preventing concurrent multi-incident double-booking.",
        "inputSchema": {
            "type": "object",
            "required": ["case_id", "zone_id", "slot_id", "start_at", "end_at"],
            "properties": {
                "case_id": {"type": "string"},
                "zone_id": {"type": "string"},
                "slot_id": {"type": "string"},
                "start_at": {"type": "string", "description": "ISO-8601 start timestamp."},
                "end_at": {"type": "string", "description": "ISO-8601 end timestamp."}
            }
        }
    },
    {
        "name": "compute_payload_hash",
        "description": "Computes canonical sorted-JSON SHA-256 payload hash of an approved action option to prevent post-approval payload tampering.",
        "inputSchema": {
            "type": "object",
            "required": ["option"],
            "properties": {
                "option": {"type": "object", "description": "Candidate option dictionary containing actions."}
            }
        }
    },
    {
        "name": "verify_approval",
        "description": "Verifies that an Action Center human decision is valid, timely, uncorrupted, and cryptographically signed with HMAC.",
        "inputSchema": {
            "type": "object",
            "required": ["approval_decision", "selected_option", "current_plan_version"],
            "properties": {
                "approval_decision": {"type": "object", "description": "Human approval decision payload."},
                "selected_option": {"type": "object", "description": "Approved candidate option payload."},
                "current_plan_version": {"type": "integer", "description": "Current active plan version."}
            }
        }
    }
]


def handle_tool_call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    if name == "validate_plan_feasibility":
        passed, violations = VALIDATOR.validate_plan_feasibility(
            plan=arguments["plan"],
            venue_zones=arguments["venue_zones"],
            schedule_items=arguments["schedule_items"],
            vendors=arguments.get("vendors"),
        )
        return {"passed": passed, "violations_count": len(violations), "violations": violations}

    elif name == "check_evidence_freshness":
        rec = arguments["evidence_record"]
        max_age = arguments.get("max_age_hours", 24.0)
        is_fresh, reason = VALIDATOR.check_evidence_freshness(rec, max_age_hours=max_age)
        return {"is_fresh": is_fresh, "reason": reason}

    elif name == "acquire_zone_reservation":
        ok, err = LOCK_MANAGER.acquire_zone_lock(
            case_id=arguments["case_id"],
            zone_id=arguments["zone_id"],
            slot_id=arguments["slot_id"],
            start_at=arguments["start_at"],
            end_at=arguments["end_at"],
        )
        return {"lock_acquired": ok, "error": err}

    elif name == "compute_payload_hash":
        h = APPROVAL_GATE.compute_payload_hash(arguments["option"])
        return {"payload_hash": h}

    elif name == "verify_approval":
        ok, err = APPROVAL_GATE.verify_approval(
            approval_decision=arguments["approval_decision"],
            selected_option=arguments["selected_option"],
            current_plan_version=arguments["current_plan_version"],
        )
        return {"valid": ok, "error": err}

    raise ValueError(f"Unknown tool: {name}")


def main():
    """Stdio JSON-RPC 2.0 loop for MCP protocol."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            req_id = req.get("id")
            method = req.get("method")

            if method == "tools/list":
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": TOOLS_MANIFEST}
                }
            elif method == "tools/call":
                params = req.get("params", {})
                name = params.get("name")
                args = params.get("arguments", {})
                tool_result = handle_tool_call(name, args)
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps(tool_result, indent=2)}
                        ]
                    }
                }
            elif method == "initialize":
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "serverInfo": {
                            "name": "eventrescue-mcp-server",
                            "version": "1.0.0"
                        },
                        "capabilities": {"tools": {}}
                    }
                }
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method '{method}' not found"}
                }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        except Exception as e:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32603, "message": str(e)}
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
