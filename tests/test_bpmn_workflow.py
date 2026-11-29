"""
BPMN 2.0 XML and BPMNDI Structural Integrity Tests for maestro_workflow.bpmn
"""

import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT_DIR = Path(__file__).resolve().parent.parent
BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
BPMNDI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
NS = {"bpmn": BPMN_NS, "bpmndi": BPMNDI_NS}

FLOW_NODE_TAGS = {
    f"{{{BPMN_NS}}}startEvent",
    f"{{{BPMN_NS}}}endEvent",
    f"{{{BPMN_NS}}}serviceTask",
    f"{{{BPMN_NS}}}userTask",
    f"{{{BPMN_NS}}}task",
    f"{{{BPMN_NS}}}exclusiveGateway",
    f"{{{BPMN_NS}}}parallelGateway",
    f"{{{BPMN_NS}}}inclusiveGateway",
    f"{{{BPMN_NS}}}subProcess",
    f"{{{BPMN_NS}}}boundaryEvent",
}


class TestBPMNWorkflow(unittest.TestCase):
    def setUp(self):
        self.tree = ET.parse(ROOT_DIR / "maestro_workflow.bpmn")
        self.root = self.tree.getroot()
        self.process = self.root.find("bpmn:process", NS)
        self.assertIsNotNone(self.process)

    def _validate_scope(self, container_elem, scope_name: str):
        flow_nodes = {
            child.attrib["id"]: child
            for child in container_elem
            if child.tag in FLOW_NODE_TAGS and "id" in child.attrib
        }
        seq_flows = {
            child.attrib["id"]: child
            for child in container_elem
            if child.tag == f"{{{BPMN_NS}}}sequenceFlow"
        }

        incoming_by_node = {nid: set() for nid in flow_nodes}
        outgoing_by_node = {nid: set() for nid in flow_nodes}

        for fid, flow in seq_flows.items():
            src = flow.attrib.get("sourceRef")
            tgt = flow.attrib.get("targetRef")
            self.assertIn(src, flow_nodes, f"{scope_name} sequenceFlow '{fid}' sourceRef '{src}' missing")
            self.assertIn(tgt, flow_nodes, f"{scope_name} sequenceFlow '{fid}' targetRef '{tgt}' missing")
            outgoing_by_node[src].add(fid)
            incoming_by_node[tgt].add(fid)

        for nid, node in flow_nodes.items():
            declared_in = {el.text for el in node.findall("bpmn:incoming", NS) if el.text}
            declared_out = {el.text for el in node.findall("bpmn:outgoing", NS) if el.text}
            self.assertEqual(
                declared_in,
                incoming_by_node[nid],
                f"{scope_name} node '{nid}' <incoming> mismatch: {declared_in} vs {incoming_by_node[nid]}",
            )
            self.assertEqual(
                declared_out,
                outgoing_by_node[nid],
                f"{scope_name} node '{nid}' <outgoing> mismatch: {declared_out} vs {outgoing_by_node[nid]}",
            )

            if node.tag == f"{{{BPMN_NS}}}endEvent":
                self.assertEqual(
                    len(incoming_by_node[nid]),
                    1,
                    f"{scope_name} endEvent '{nid}' must have exactly 1 synchronized incoming flow",
                )

            if node.tag == f"{{{BPMN_NS}}}boundaryEvent":
                attached = node.attrib.get("attachedToRef")
                self.assertIn(attached, flow_nodes, f"boundaryEvent '{nid}' attachedToRef '{attached}' missing")

        return flow_nodes, seq_flows

    def test_top_level_and_subprocess_flow_and_incoming_outgoing_integrity(self):
        top_nodes, top_flows = self._validate_scope(self.process, "Process_EventRescueMaestro")

        # Validate lanes cover 100% of top-level flowNodes with zero dangling refs
        lane_refs = []
        for lane in self.process.findall("bpmn:laneSet/bpmn:lane", NS):
            for ref in lane.findall("bpmn:flowNodeRef", NS):
                self.assertIn(ref.text, top_nodes, f"Dangling lane flowNodeRef '{ref.text}'")
                lane_refs.append(ref.text)
        self.assertEqual(len(lane_refs), len(set(lane_refs)), "Duplicate flowNodeRef across lanes")
        self.assertEqual(set(lane_refs), set(top_nodes.keys()), "Lanes must cover all top-level flowNodes")

        # Validate subprocess scope & generalized wave design
        subproc = top_nodes.get("SubProcess_ExecuteActionDAG")
        self.assertIsNotNone(subproc)
        sub_nodes, sub_flows = self._validate_scope(subproc, "SubProcess_ExecuteActionDAG")
        self.assertGreaterEqual(len(sub_nodes), 5)
        self.assertGreaterEqual(len(sub_flows), 4)

        # Ensure no hardcoded E-01 task IDs or names remain in subprocess
        sub_xml = ET.tostring(subproc, encoding="unicode")
        for forbidden in [
            "Task_MockZoneAdapter",
            "Task_MockScheduleAdapter",
            "Task_MockVendorAdapter",
            "Task_MockCheckinAdapter",
            "Task_MockCommsAdapter",
            "Confirm Hall A",
            "Move Headliner",
            "Relocate Food Truck",
        ]:
            self.assertNotIn(forbidden, sub_xml, f"Hardcoded E-01 artifact '{forbidden}' still in SubProcess_ExecuteActionDAG")

        # Ensure parallel fork inside subprocess is joined by a parallelGateway before EndEvent_SubActions
        parallel_gateways = [n for n in sub_nodes.values() if n.tag == f"{{{BPMN_NS}}}parallelGateway"]
        self.assertGreaterEqual(len(parallel_gateways), 2, "Expected fork and join parallelGateways in SubProcess_ExecuteActionDAG")

    def test_bpmndi_shapes_and_edges_integrity(self):
        top_nodes, top_flows = self._validate_scope(self.process, "Process_EventRescueMaestro")
        plane = self.root.find("bpmndi:BPMNDiagram/bpmndi:BPMNPlane", NS)
        self.assertIsNotNone(plane)

        all_known_ids = {el.attrib["id"] for el in self.root.iter() if "id" in el.attrib}
        shape_refs = set()
        edge_refs = set()

        for shape in plane.findall("bpmndi:BPMNShape", NS):
            ref = shape.attrib.get("bpmnElement")
            self.assertIn(ref, all_known_ids, f"BPMNShape references missing element '{ref}'")
            shape_refs.add(ref)

        for edge in plane.findall("bpmndi:BPMNEdge", NS):
            ref = edge.attrib.get("bpmnElement")
            self.assertIn(ref, all_known_ids, f"BPMNEdge references missing element '{ref}'")
            edge_refs.add(ref)

        self.assertTrue(set(top_nodes.keys()).issubset(shape_refs), "Every top-level flowNode must have a BPMNShape")
        self.assertEqual(set(top_flows.keys()), edge_refs, "Every top-level sequenceFlow must have a BPMNEdge")

    def test_error_codes_and_gateway_decisions_align_with_runtime_and_schemas(self):
        error_elem = self.root.find("bpmn:error[@id='Error_AdapterFailure']", NS)
        self.assertIsNotNone(error_elem)
        self.assertEqual(error_elem.attrib.get("errorCode"), "ERR_SIMULATED_FAILURE")

        with open(ROOT_DIR / "contracts" / "human-approval.schema.json", "r", encoding="utf-8") as f:
            approval_schema = json.load(f)
        allowed_decisions = set(approval_schema["properties"]["decision"]["enum"])

        gateway = self.process.find("bpmn:exclusiveGateway[@id='Gateway_ApprovalDecision']", NS)
        self.assertIsNotNone(gateway)
        flow_map = {
            sf.attrib["id"]: sf
            for sf in self.process.findall("bpmn:sequenceFlow", NS)
            if sf.attrib.get("sourceRef") == "Gateway_ApprovalDecision"
        }

        cond_text = " ".join(
            (sf.find("bpmn:conditionExpression", NS).text or "")
            for sf in flow_map.values()
            if sf.find("bpmn:conditionExpression", NS) is not None
        )
        for required_dec in ("APPROVE", "EDIT_AND_RESUBMIT", "REQUEST_INFORMATION", "ESCALATE"):
            self.assertIn(required_dec, allowed_decisions)
            self.assertIn(f"'{required_dec}'", cond_text, f"Gateway_ApprovalDecision missing '{required_dec}' condition")
        self.assertEqual(gateway.attrib.get("default"), "Flow_Decision_Rejected")


if __name__ == "__main__":
    unittest.main()
