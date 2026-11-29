"""
Deterministic Validation and Feasibility Gate for EventRescue Maestro
Validates schemas, evidence freshness, entity cross-references, capacity, accessibility, and DAG acyclicity.
"""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import jsonschema
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "contracts"
DATA_DIR = Path(__file__).resolve().parent.parent / "synthetic-data"


STATIC_EVIDENCE_TYPES = {
    "ORGANIZATIONAL_POLICY",
    "AUDIT_REPORT",
    "VENUE_SPECIFICATION",
    "CONTRACTUAL_AGREEMENT",
}

REQUIRED_ACCESSIBLE_FEATURES = {
    "STEP_FREE",
    "STEP_FREE_ACCESS",
    "RAMP_ACCESS",
    "ELEVATOR",
    "ELEVATOR_ACCESS",
    "PAVED_PATHWAYS",
}


class ValidationError(Exception):
    pass


class Validator:
    def __init__(self, schemas_dir: Optional[Path] = None, data_dir: Optional[Path] = None):
        self.schemas_dir = schemas_dir or SCHEMAS_DIR
        self.data_dir = data_dir or DATA_DIR
        self._schemas: Dict[str, Dict[str, Any]] = {}
        self._registry: Registry = Registry()
        self._validators: Dict[str, Draft202012Validator] = {}
        self._load_schemas()

    @staticmethod
    def _parse_iso_utc(dt_str: Optional[str]) -> Optional[datetime.datetime]:
        """Safely parse ISO datetime string and normalize to timezone-aware UTC."""
        if not dt_str or not isinstance(dt_str, str):
            return None
        try:
            cleaned = dt_str.strip()
            if cleaned.endswith("Z") or cleaned.endswith("z"):
                cleaned = cleaned[:-1] + "+00:00"
            dt = datetime.datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return dt
        except Exception:
            return None

    def _load_schemas(self):
        for s_file in self.schemas_dir.glob("*.json"):
            with open(s_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._schemas[s_file.name] = data
                res = Resource.from_contents(data)
                self._registry = self._registry.with_resource(uri=s_file.name, resource=res)
                if "$id" in data:
                    self._registry = self._registry.with_resource(uri=data["$id"], resource=res)

        for s_name, s_data in self._schemas.items():
            self._validators[s_name] = Draft202012Validator(s_data, registry=self._registry)

    def validate_schema(self, payload: Dict[str, Any], schema_name: str) -> Tuple[bool, Optional[str]]:
        """Validate a Python dict against a stored JSON schema."""
        if schema_name not in self._validators:
            raise ValidationError(f"Schema not found: {schema_name}")
        validator = self._validators[schema_name]
        try:
            validator.validate(instance=payload)
            return True, None
        except jsonschema.ValidationError as err:
            return False, f"Schema validation error in {schema_name}: {err.message} (path: {list(err.path)})"

    def check_evidence_freshness(
        self,
        evidence_dict: Dict[str, Any],
        max_age_hours: float = 24.0,
        reference_time: Optional[datetime.datetime] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if an evidence artifact was published within the freshness window.
        Dynamic signals default to 24h; static policies/audits allow up to 1 year.
        """
        published_str = evidence_dict.get("published_at")
        if not published_str:
            return False, "Missing published_at timestamp"

        evidence_type = evidence_dict.get("evidence_type")
        effective_limit_hours = 8760.0 if evidence_type in STATIC_EVIDENCE_TYPES else max_age_hours

        try:
            norm_pub = published_str.strip()
            if norm_pub.endswith("Z") or norm_pub.endswith("z"):
                norm_pub = norm_pub[:-1] + "+00:00"
            pub_time = datetime.datetime.fromisoformat(norm_pub)
        except Exception:
            return False, f"Invalid ISO-8601 timestamp: {published_str}"

        ref_time = reference_time or datetime.datetime.now(datetime.timezone.utc)
        if pub_time.tzinfo is None:
            pub_time = pub_time.replace(tzinfo=datetime.timezone.utc)
        if ref_time.tzinfo is None:
            ref_time = ref_time.replace(tzinfo=datetime.timezone.utc)

        age = ref_time - pub_time
        age_hours = age.total_seconds() / 3600.0

        if age_hours < -0.05:
            return False, f"Evidence timestamp is in the future: {published_str} (clock skew: {age_hours:.2f}h)"

        if age_hours > effective_limit_hours:
            return False, f"Evidence is stale: published {age_hours:.1f} hours ago (limit: {effective_limit_hours}h)"
        return True, None

    def check_dag_acyclic(self, actions: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
        """
        Verify that action dependencies form an acyclic directed graph (DAG).
        """
        adj: Dict[str, List[str]] = {}
        all_ids: Set[str] = set()

        seen_ids: Set[str] = set()
        for act in actions:
            act_id = act.get("action_id")
            if not act_id:
                return False, "Action missing action_id"
            if act_id in seen_ids:
                return False, f"Duplicate action_id '{act_id}' found in recovery actions"
            seen_ids.add(act_id)
            all_ids.add(act_id)
            adj[act_id] = act.get("depends_on", [])

        # Check references exist
        for act_id, deps in adj.items():
            for dep in deps:
                if dep not in all_ids:
                    return False, f"Action {act_id} depends on unknown action {dep}"

        # Cycle detection using DFS
        visited: Dict[str, int] = {aid: 0 for aid in all_ids}  # 0=unvisited, 1=visiting, 2=visited

        def dfs(node: str) -> bool:
            visited[node] = 1
            for neighbor in adj.get(node, []):
                if visited[neighbor] == 1:
                    return True  # Cycle detected
                if visited[neighbor] == 0:
                    if dfs(neighbor):
                        return True
            visited[node] = 2
            return False

        for node in all_ids:
            if visited[node] == 0:
                if dfs(node):
                    return False, f"Circular dependency cycle detected involving action {node}"

        return True, None

    def check_action_feasibility(
        self,
        action: Dict[str, Any],
        venue_zones: Dict[str, Dict[str, Any]],
        schedule_items: Dict[str, Dict[str, Any]],
        vendors: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Evaluate feasibility of an individual action against deterministic rules.
        Returns (is_feasible, blocking_rule, explanation).
        """
        action_type = action.get("action_type")
        payload = action.get("proposed_payload", {})

        # Lazy load vendors if not provided
        vendors_path = self.data_dir / "vendors.json"
        if vendors is None and vendors_path.exists():
            try:
                with open(vendors_path, "r", encoding="utf-8") as f:
                    vendors = {v["vendor_id"]: v for v in json.load(f)}
            except Exception:
                vendors = {}

        # 1. MOVE_SCHEDULE_ITEM: Capacity, Certified Step-Free Access, Cumulative Collisions
        if action_type == "MOVE_SCHEDULE_ITEM":
            to_zone_id = payload.get("to_zone_id") or payload.get("new_zone_id")
            sched_id = action.get("target_id") or payload.get("schedule_item_id")

            if not to_zone_id or to_zone_id not in venue_zones:
                return False, "UNKNOWN_ZONE", f"Target zone '{to_zone_id}' does not exist"

            target_zone = venue_zones[to_zone_id]
            zone_capacity = target_zone.get("capacity", 0)

            # Determine attendee estimate
            audience = payload.get("audience_estimate")
            if audience is None and sched_id in schedule_items:
                audience = schedule_items[sched_id].get("audience_estimate", 0)
            audience = audience or 0

            # Rule 1: Capacity check
            if audience > zone_capacity:
                return (
                    False,
                    "CAPACITY_EXCEEDED",
                    f"{to_zone_id} maximum capacity is {zone_capacity}, which is less than requested {audience} attendees.",
                )

            # Rule 2: Certified Accessibility Check (Item 3.1)
            accessibility_features = target_zone.get("accessibility_features", [])
            has_certified_access = any(f in REQUIRED_ACCESSIBLE_FEATURES for f in accessibility_features)
            if not has_certified_access:
                return (
                    False,
                    "ACCESSIBILITY_VIOLATION",
                    f"{to_zone_id} lacks wheelchair access and certified step-free ingress.",
                )

            # Rule 3: Cumulative Capacity & Schedule Overlap Collision Detection (Item 3.2)
            if sched_id in schedule_items:
                target_slot = schedule_items[sched_id]
                slot_start = self._parse_iso_utc(target_slot.get("start_at", ""))
                slot_end = self._parse_iso_utc(target_slot.get("end_at", ""))
                cumulative_audience = audience

                if slot_start and slot_end:
                    for other_sid, other_slot in schedule_items.items():
                        if other_sid == sched_id:
                            continue
                        if other_slot.get("zone_id") == to_zone_id:
                            o_start = self._parse_iso_utc(other_slot.get("start_at", ""))
                            o_end = self._parse_iso_utc(other_slot.get("end_at", ""))
                            # Intersecting intervals: slot_start < o_end and slot_end > o_start
                            if o_start and o_end and slot_start < o_end and slot_end > o_start:
                                cumulative_audience += other_slot.get("audience_estimate", 0)

                    if cumulative_audience > zone_capacity:
                        return (
                            False,
                            "CUMULATIVE_CAPACITY_EXCEEDED",
                            f"{to_zone_id} cumulative concurrent audience ({cumulative_audience}) exceeds maximum capacity ({zone_capacity}).",
                        )

        # 2. RELOCATE_VENDOR: Allowed uses and 3-Phase Power verification (Item 3.3)
        elif action_type == "RELOCATE_VENDOR":
            to_zone_id = payload.get("to_zone_id") or payload.get("new_zone_id")
            if not to_zone_id or to_zone_id not in venue_zones:
                return False, "UNKNOWN_ZONE", f"Target zone '{to_zone_id}' does not exist"
            target_zone = venue_zones[to_zone_id]
            allowed_uses = target_zone.get("allowed_uses", [])
            if "FOOD_TRUCKS" not in allowed_uses and "VENDORS" not in allowed_uses and "BACKUP_FOOD_STALLS" not in allowed_uses:
                return (
                    False,
                    "VENDOR_USE_DISALLOWED",
                    f"{to_zone_id} does not allow food/vendor installations.",
                )

            vendor_id = payload.get("vendor_id") or action.get("target_id")
            if vendors and vendor_id in vendors:
                vendor_data = vendors[vendor_id]
                reqs = vendor_data.get("requirements", [])
                zone_power = target_zone.get("power_supplies", [])
                for r in reqs:
                    if "POWER" in r or "PHASE" in r:
                        clean_req = r.replace("_POWER", "")
                        if clean_req not in zone_power:
                            return (
                                False,
                                "ELECTRICAL_INCOMPATIBILITY",
                                f"Zone '{to_zone_id}' lacks required electrical supply '{clean_req}' for vendor '{vendor_id}' (available: {zone_power}).",
                            )

        # 3. CONFIRM_ZONE_STATUS (Item 3.4)
        elif action_type == "CONFIRM_ZONE_STATUS":
            zid = payload.get("zone_id") or action.get("target_id")
            if not zid or zid not in venue_zones:
                return False, "UNKNOWN_ZONE", f"Target zone '{zid}' does not exist in venue registry."
            if venue_zones[zid].get("status") != "ACTIVE":
                return False, "ZONE_INACTIVE", f"Target zone '{zid}' is currently decommissioned or inactive."

        # 4. SWITCH_CHECKIN_MODE (Item 3.4)
        elif action_type == "SWITCH_CHECKIN_MODE":
            zid = payload.get("zone_id") or action.get("target_id")
            if zid and zid not in venue_zones:
                return False, "UNKNOWN_ZONE", f"Target zone '{zid}' does not exist for scanner switch."
            mode = payload.get("mode", "OFFLINE_CACHED_QR")
            allowed_modes = {"ONLINE", "OFFLINE_CACHED_QR", "OFFLINE_EMERGENCY"}
            if mode not in allowed_modes:
                return False, "INVALID_CHECKIN_MODE", f"Check-in mode '{mode}' must be one of {allowed_modes}."

        # 5. STAGE_ATTENDEE_UPDATE (Item 3.4)
        elif action_type == "STAGE_ATTENDEE_UPDATE":
            body = payload.get("body", "")
            if not body and not payload.get("headline"):
                return False, "EMPTY_ANNOUNCEMENT", "Public announcement update requires non-empty body or headline."
            if len(body) > 1000:
                return False, "ANNOUNCEMENT_TOO_LONG", f"Announcement body exceeds 1000 character limit ({len(body)} chars)."

        # 6. PUBLISH_ATTENDEE_UPDATE (Item 3.4)
        elif action_type == "PUBLISH_ATTENDEE_UPDATE":
            channels = payload.get("channels", ["SMS_ALERT"])
            if not channels or not isinstance(channels, list):
                return False, "NO_DISTRIBUTION_CHANNELS", "Public distribution requires at least one target channel."
            body = payload.get("body", "") or payload.get("message", "")
            if len(body) > 1000:
                return False, "ANNOUNCEMENT_TOO_LONG", f"Announcement body exceeds 1000 character limit ({len(body)} chars)."
            if not any(payload.get(k) for k in ("body", "headline", "message", "template_id")):
                return False, "EMPTY_ANNOUNCEMENT", "Public distribution requires message, body, headline, or template_id."

        # 7. DISPATCH_VENDOR_NOTICE (Item 3.4)
        elif action_type == "DISPATCH_VENDOR_NOTICE":
            vid = payload.get("vendor_id") or action.get("target_id")
            if not vid:
                return False, "MISSING_TARGET_VENDOR", "Vendor dispatch action must specify a target vendor ID."
            if vendors and vid not in vendors:
                return False, "UNKNOWN_VENDOR", f"Target vendor '{vid}' does not exist in vendor registry."

        # 8. DISPATCH_SAFETY_INSPECTOR (Item 3.4)
        elif action_type == "DISPATCH_SAFETY_INSPECTOR":
            zid = payload.get("zone_id") or action.get("target_id")
            if zid and zid not in venue_zones:
                return False, "UNKNOWN_ZONE", f"Target zone '{zid}' does not exist for inspector dispatch."

        else:
            return False, "UNSUPPORTED_ACTION_TYPE", f"Action type '{action_type}' is not allowlisted."

        return True, None, None

    def validate_plan_feasibility(
        self,
        plan: Dict[str, Any],
        venue_zones: Dict[str, Dict[str, Any]],
        schedule_items: Dict[str, Dict[str, Any]],
        vendors: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Validate feasibility of all options and actions in a recovery plan.
        Returns (all_passed, list_of_violations).
        """
        violations = []
        for opt in plan.get("options", []):
            opt_id = opt.get("option_id")
            actions = opt.get("actions", [])

            # DAG check
            is_dag, dag_err = self.check_dag_acyclic(actions)
            if not is_dag:
                violations.append({
                    "option_id": opt_id,
                    "blocking_rule": "CYCLIC_DEPENDENCY",
                    "details": dag_err
                })

            # Action feasibility checks
            for act in actions:
                passed, rule, msg = self.check_action_feasibility(act, venue_zones, schedule_items, vendors)
                if not passed:
                    violations.append({
                        "option_id": opt_id,
                        "action_id": act.get("action_id"),
                        "blocking_rule": rule,
                        "details": msg,
                    })

        return len(violations) == 0, violations
