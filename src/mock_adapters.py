"""
Mock Action Adapters with Idempotency, Retry Loops, and Fault Injection for EventRescue Maestro.
"""

import copy
import datetime
import random
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from src.connectors import DEFAULT_CONNECTOR_REGISTRY


ACTION_ADAPTER_MAPPING = {
    "CONFIRM_ZONE_STATUS": "MOCK_ZONE_COORDINATOR",
    "MOVE_SCHEDULE_ITEM": "MOCK_SCHEDULE_SERVICE",
    "RELOCATE_VENDOR": "MOCK_VENDOR_DISPATCH",
    "SWITCH_CHECKIN_MODE": "MOCK_CHECKIN_MANAGER",
    "STAGE_ATTENDEE_UPDATE": "MOCK_COMMS_GATEWAY",
    "PUBLISH_ATTENDEE_UPDATE": "MOCK_COMMS_GATEWAY",
    "DISPATCH_VENDOR_NOTICE": "MOCK_VENDOR_DISPATCH",
    "DISPATCH_SAFETY_INSPECTOR": "MOCK_SAFETY_DISPATCH",
}


class MockActionEngine:
    def __init__(self, max_retries: int = 2, base_backoff: float = 0.005, max_backoff: float = 0.05):
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0 or max_retries > 4:
            raise ValueError(
                f"max_retries must be an integer between 0 and 4 (inclusive) to keep attempt_number <= 5; got {max_retries!r}."
            )
        self.max_retries = max_retries
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff
        self._executed_idempotency_keys: Dict[str, Dict[str, Any]] = {}
        self._fault_injection_rules: Dict[str, Dict[str, Any]] = {}
        self._attempt_counters: Dict[str, int] = {}
        self.last_compensation_results: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        self._key_locks: Dict[str, List[Any]] = {}
        self._reset_epoch: int = 0

    def configure_fault(self, action_id: str, fault_type: str, fail_attempts: int = 1):
        """
        Configure fault injection for testing.
        fault_type: 'TRANSIENT' (fails fail_attempts times then succeeds) or 'PERMANENT'
        """
        with self._lock:
            self._fault_injection_rules[action_id] = {
                "fault_type": fault_type,
                "fail_attempts": fail_attempts,
            }

    def reset(self):
        with self._lock:
            self._reset_epoch += 1
            self._executed_idempotency_keys.clear()
            self._fault_injection_rules.clear()
            self._attempt_counters.clear()
            self.last_compensation_results.clear()
            self._key_locks.clear()

    def execute_action(
        self,
        action: Dict[str, Any],
        case_id: str,
        plan_version: int,
        audit_callback: Optional[Callable[..., None]] = None,
    ) -> Dict[str, Any]:
        """
        Execute an individual action through its mock adapter with idempotency and retry handling.
        """
        action_id = action["action_id"]
        action_type = action["action_type"]
        idem_key = action.get("idempotency_key") or f"IDEM-{case_id}-{action_id}-V{plan_version}"
        adapter_name = ACTION_ADAPTER_MAPPING.get(action_type, "MOCK_ZONE_COORDINATOR")

        with self._lock:
            key_entry = self._key_locks.get(idem_key)
            if key_entry is None:
                key_entry = [threading.RLock(), 0]
                self._key_locks[idem_key] = key_entry
            key_entry[1] += 1
            key_lock = key_entry[0]

        try:
            with key_lock:
                # 1. Check idempotency registry (serialized per idempotency_key)
                cached_result: Optional[Dict[str, Any]] = None
                with self._lock:
                    if idem_key in self._executed_idempotency_keys:
                        cached_result = copy.deepcopy(self._executed_idempotency_keys[idem_key])
                        cached_result["is_idempotent_replay"] = True
                    start_epoch = self._reset_epoch

                if cached_result is not None:
                    if audit_callback:
                        audit_callback(
                            event_type="ACTION_COMPLETED" if cached_result.get("status") == "SUCCESS" else "ACTION_FAILED",
                            actor_type="ADAPTER",
                            actor_id=adapter_name,
                            reason=f"Idempotent replay for key {idem_key}",
                            details=cached_result,
                        )
                    return cached_result

                # 2. Execution loop with retries
                current_attempt = 0
                total_allowed_attempts = self.max_retries + 1

                while current_attempt < total_allowed_attempts:
                    current_attempt += 1
                    with self._lock:
                        self._attempt_counters[action_id] = self._attempt_counters.get(action_id, 0) + 1
                        fault = self._fault_injection_rules.get(action_id)
                    exec_id = f"EXEC-{uuid.uuid4().hex[:12].upper()}"
                    dispatched_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

                    # Check fault injection
                    is_fault = False
                    fault_retryable = False

                    if fault:
                        if fault["fault_type"] == "TRANSIENT":
                            if current_attempt <= fault["fail_attempts"]:
                                is_fault = True
                                fault_retryable = True
                        elif fault["fault_type"] == "PERMANENT":
                            is_fault = True
                            fault_retryable = False

                    if is_fault:
                        completed_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
                        if fault_retryable and current_attempt < total_allowed_attempts:
                            delay = min(self.max_backoff, self.base_backoff * (2 ** (current_attempt - 1)))
                            jittered = random.uniform(0.5 * delay, delay)
                            time.sleep(jittered)

                            if audit_callback:
                                audit_callback(
                                    event_type="ACTION_RETRYING",
                                    actor_type="ADAPTER",
                                    actor_id=adapter_name,
                                    reason=f"Transient 503 error on attempt {current_attempt}; retrying after {jittered:.4f}s backoff",
                                    details={"action_id": action_id, "attempt": current_attempt, "backoff_seconds": jittered},
                                )
                            continue  # Retry
                        else:
                            # Final failure
                            fail_result = {
                                "execution_id": exec_id,
                                "action_id": action_id,
                                "action_type": action_type,
                                "target_id": action.get("target_id", "N/A"),
                                "case_id": case_id,
                                "plan_version": plan_version,
                                "idempotency_key": idem_key,
                                "status": "PERMANENT_FAILURE",
                                "attempt_number": current_attempt,
                                "max_retries": self.max_retries,
                                "dispatched_at": dispatched_at,
                                "completed_at": completed_at,
                                "mock_adapter_name": adapter_name,
                                "response_payload": {
                                    "action_type": action_type,
                                    "target_id": action.get("target_id", "N/A"),
                                },
                                "error_details": {
                                    "error_code": "ERR_SIMULATED_FAILURE",
                                    "message": f"Adapter {adapter_name} failed permanently on attempt {current_attempt}",
                                    "retryable": False,
                                },
                            }
                            with self._lock:
                                if self._reset_epoch == start_epoch:
                                    self._executed_idempotency_keys[idem_key] = copy.deepcopy(fail_result)

                            if audit_callback:
                                audit_callback(
                                    event_type="ACTION_FAILED",
                                    actor_type="ADAPTER",
                                    actor_id=adapter_name,
                                    reason="Action failed permanently",
                                    details=fail_result,
                                )
                            return fail_result

                    # Route to Integration Service connector registry
                    connector_meta = None
                    if action_type == "PUBLISH_ATTENDEE_UPDATE":
                        pld = action.get("proposed_payload", {})
                        connector_meta = DEFAULT_CONNECTOR_REGISTRY.dispatch_attendee_notice(
                            str(pld.get("body") or pld.get("message") or "Emergency announcement dispatched")
                        )
                    elif action_type == "DISPATCH_VENDOR_NOTICE":
                        pld = action.get("proposed_payload", {})
                        connector_meta = DEFAULT_CONNECTOR_REGISTRY.dispatch_vendor_notice(
                            str(pld.get("vendor_id") or action.get("target_id") or "VEND"),
                            "Vendor Emergency Notice",
                            str(pld.get("body") or "Vendor relocation notice"),
                        )
                    elif action_type == "SWITCH_CHECKIN_MODE":
                        pld = action.get("proposed_payload", {})
                        connector_meta = DEFAULT_CONNECTOR_REGISTRY.dispatch_scanner_mode(
                            str(pld.get("zone_id") or action.get("target_id") or "ZONE"),
                            str(pld.get("mode", "OFFLINE_CACHED_QR")),
                        )

                    # Successful execution
                    completed_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    resp_pld = {
                        "simulated_ack": True,
                        "target_id": action.get("target_id"),
                        "action_type": action_type,
                        "message": f"Action {action_id} executed successfully by {adapter_name}",
                    }
                    if connector_meta:
                        resp_pld["integration_service"] = connector_meta

                    success_result = {
                        "execution_id": exec_id,
                        "action_id": action_id,
                        "action_type": action_type,
                        "target_id": action.get("target_id", "N/A"),
                        "case_id": case_id,
                        "plan_version": plan_version,
                        "idempotency_key": idem_key,
                        "status": "SUCCESS",
                        "attempt_number": current_attempt,
                        "max_retries": self.max_retries,
                        "dispatched_at": dispatched_at,
                        "completed_at": completed_at,
                        "mock_adapter_name": adapter_name,
                        "response_payload": resp_pld,
                    }
                    # Record in idempotency cache
                    with self._lock:
                        if self._reset_epoch == start_epoch:
                            self._executed_idempotency_keys[idem_key] = copy.deepcopy(success_result)

                    if audit_callback:
                        audit_callback(
                            event_type="ACTION_COMPLETED",
                            actor_type="ADAPTER",
                            actor_id=adapter_name,
                            reason=f"Action completed on attempt {current_attempt}",
                            details=success_result,
                        )
                    return success_result

                # Fallback if loop exited without return
                now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
                fallback_fail = {
                    "execution_id": f"EXEC-{uuid.uuid4().hex[:12].upper()}",
                    "action_id": action_id,
                    "action_type": action_type,
                    "target_id": action.get("target_id", "N/A"),
                    "case_id": case_id,
                    "plan_version": plan_version,
                    "idempotency_key": idem_key,
                    "status": "PERMANENT_FAILURE",
                    "attempt_number": current_attempt,
                    "max_retries": self.max_retries,
                    "dispatched_at": now_iso,
                    "completed_at": now_iso,
                    "mock_adapter_name": adapter_name,
                    "response_payload": {
                        "action_type": action_type,
                        "target_id": action.get("target_id", "N/A"),
                    },
                    "error_details": {
                        "error_code": "ERR_MAX_RETRIES_EXCEEDED",
                        "message": "Max retries exceeded",
                        "retryable": False,
                    },
                }
                with self._lock:
                    if self._reset_epoch == start_epoch:
                        self._executed_idempotency_keys[idem_key] = copy.deepcopy(fallback_fail)
                return fallback_fail
        finally:
            with self._lock:
                key_entry[1] -= 1
                if key_entry[1] == 0 and self._key_locks.get(idem_key) is key_entry:
                    del self._key_locks[idem_key]

    def execute_plan(
        self,
        actions: List[Dict[str, Any]],
        case_id: str,
        plan_version: int,
        audit_callback: Optional[Callable[..., None]] = None,
    ) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Execute an ordered set of actions respecting dependencies (DAG) using topological waves.
        If an upstream action fails, downstream dependent actions are skipped.
        Returns (all_successful, list_of_action_results).
        """
        results: List[Dict[str, Any]] = []
        successful_action_ids: Set[str] = set()
        failed_action_ids: Set[str] = set()
        all_success = True

        import concurrent.futures

        waves = self.partition_into_topological_waves(actions)
        for wave in waves:
            ready_actions = []
            for act in wave:
                act_id = act["action_id"]
                deps = act.get("depends_on", [])

                # Item 5.3: Positive assertion on upstream dependency satisfaction
                deps_satisfied = all(d in successful_action_ids for d in deps)
                if not deps_satisfied:
                    failed_action_ids.add(act_id)
                    all_success = False
                    now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    act_type = act.get("action_type", "ACTION")
                    skipped_result = {
                        "execution_id": f"EXEC-{uuid.uuid4().hex[:12].upper()}",
                        "action_id": act_id,
                        "action_type": act_type,
                        "target_id": act.get("target_id", "N/A"),
                        "case_id": case_id,
                        "plan_version": plan_version,
                        "idempotency_key": act.get("idempotency_key") or f"IDEM-{case_id}-{act_id}-V{plan_version}",
                        "status": "SKIPPED_UPSTREAM_FAILED",
                        "attempt_number": 0,
                        "max_retries": self.max_retries,
                        "dispatched_at": now_str,
                        "completed_at": now_str,
                        "mock_adapter_name": ACTION_ADAPTER_MAPPING.get(act_type, "MOCK_ZONE_COORDINATOR"),
                        "response_payload": {
                            "action_type": act_type,
                            "target_id": act.get("target_id"),
                        },
                        "error_details": {
                            "error_code": "ERR_UPSTREAM_DEPENDENCY_FAILED",
                            "message": f"Paused because upstream dependency in {deps} failed or was unscheduled.",
                            "retryable": False,
                        },
                    }
                    results.append(skipped_result)
                    if audit_callback:
                        audit_callback(
                            event_type="ACTION_FAILED",
                            actor_type="SYSTEM",
                            actor_id="ORCHESTRATOR",
                            reason=f"Action {act_id} paused due to upstream prerequisite unscheduled or failed",
                            details=skipped_result,
                        )
                else:
                    ready_actions.append(act)

            if not ready_actions:
                continue

            # Execute wave actions concurrently
            if len(ready_actions) == 1:
                res = self.execute_action(ready_actions[0], case_id, plan_version, audit_callback)
                wave_results = [(ready_actions[0], res)]
            else:
                wave_results = []
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(ready_actions), 8)) as executor:
                    future_map = {
                        executor.submit(self.execute_action, act, case_id, plan_version, None): act
                        for act in ready_actions
                    }
                    for future in concurrent.futures.as_completed(future_map):
                        act = future_map[future]
                        res = future.result()
                        wave_results.append((act, res))

            # Maintain deterministic ordering by action_id matching plan
            act_order = {act["action_id"]: i for i, act in enumerate(ready_actions)}
            wave_results.sort(key=lambda item: act_order.get(item[0]["action_id"], 0))

            for act, res in wave_results:
                results.append(res)
                act_id = act["action_id"]
                if audit_callback and len(ready_actions) > 1:
                    event_type = "ACTION_COMPLETED" if res["status"] == "SUCCESS" else "ACTION_FAILED"
                    audit_callback(
                        event_type=event_type,
                        actor_type="ADAPTER",
                        actor_id=res["mock_adapter_name"],
                        reason=f"Concurrent wave action {act_id} completed with status {res['status']}",
                        details=res,
                    )

                if res["status"] == "SUCCESS":
                    successful_action_ids.add(act_id)
                else:
                    failed_action_ids.add(act_id)
                    all_success = False

        # Item 5.5: If terminal failure occurred, trigger compensating rollback actions
        if not all_success:
            has_permanent = any(r.get("status") == "PERMANENT_FAILURE" for r in results)
            if has_permanent:
                self.compensate_completed_actions(results, case_id, audit_callback)

        return all_success, results

    @staticmethod
    def partition_into_topological_waves(actions: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """
        Partition DAG actions into concurrent dependency waves (Item 5.4).
        Wave 0 contains root actions (0 dependencies).
        Wave k contains actions whose dependencies are satisfied by Waves 0..k-1.
        """
        remaining = {act["action_id"]: act for act in actions}
        completed: Set[str] = set()
        waves: List[List[Dict[str, Any]]] = []

        while remaining:
            current_wave = []
            for act_id, act in list(remaining.items()):
                deps = act.get("depends_on", [])
                if all(d in completed for d in deps):
                    current_wave.append(act)

            if not current_wave:
                # Break circular reference if any malformed
                current_wave = list(remaining.values())
                waves.append(current_wave)
                break

            for act in current_wave:
                completed.add(act["action_id"])
                del remaining[act["action_id"]]

            waves.append(current_wave)

        return waves

    def compensate_completed_actions(
        self,
        completed_results: List[Dict[str, Any]],
        case_id: str,
        audit_callback: Optional[Callable[..., None]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute compensating rollback actions in reverse topological order (Item 5.5 Saga pattern).
        """
        compensation_results = []
        for res in reversed(completed_results):
            if res.get("status") == "SUCCESS":
                act_id = res["action_id"]
                comp_id = f"COMP-{act_id}"
                now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
                comp_result = {
                    "execution_id": f"EXEC-{uuid.uuid4().hex[:12].upper()}",
                    "action_id": comp_id,
                    "action_type": f"REVERT_{res.get('action_type', 'ACTION')}",
                    "target_id": res.get("target_id", "N/A"),
                    "case_id": case_id,
                    "plan_version": res.get("plan_version", 1),
                    "idempotency_key": f"IDEM-COMP-{case_id}-{act_id}",
                    "status": "COMPENSATED",
                    "attempt_number": 1,
                    "max_retries": 0,
                    "dispatched_at": now_str,
                    "completed_at": now_str,
                    "mock_adapter_name": res.get("mock_adapter_name", "MOCK_ZONE_COORDINATOR"),
                    "response_payload": {
                        "reverted_action_id": act_id,
                        "reverted": True,
                        "message": f"Compensating transaction executed: Reverted {act_id} side-effects safely.",
                    },
                }
                compensation_results.append(comp_result)
                if audit_callback:
                    audit_callback(
                        event_type="ACTION_COMPENSATED",
                        actor_type="SAGA_COORDINATOR",
                        actor_id="SAGA_ENGINE",
                        reason=f"Compensating action {comp_id} executed to restore consistency after downstream failure",
                        details=comp_result,
                    )
        with self._lock:
            self.last_compensation_results = compensation_results
        return compensation_results
