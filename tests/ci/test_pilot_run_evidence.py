import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "pilot_run_evidence.py"
SPEC = importlib.util.spec_from_file_location("pilot_run_evidence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def sample():
    task = "PHASE-A-006"
    base = "e39ae490760e01645a2f1551749229a5c455a5e3"
    head = "a" * 40
    agent = "bc-c4275f28-f8f6-4c09-8142-132dd5bd5b75"
    run = "run-eff1106f-b2e9-486d-8ee3-308a2e450813"
    return {
        "task_id": task, "base_sha": base, "head_sha": head,
        "lock": {"author": "github-actions[bot]", "status": "ACCEPTED",
                 "first_line": f"<!-- agent-loop:cursor-lock task_id={task} base_sha={base} -->",
                 "cursor_agent_id": agent, "run_id": run},
        "run": {"agentId": agent, "id": run, "status": "FINISHED"},
        "result": {"agent_id": agent, "run_id": run, "implemented_sha": head,
                   "source": "synthetic result"},
        "checks": [{"name": name, "head_sha": head, "status": "completed",
                    "conclusion": "success"} for name in MODULE.REQUIRED_CHECKS],
        "review": {"reviewed_sha": head, "verdict": "APPROVE", "edited": False,
                   "source": "synthetic review"},
    }


class EvidenceTests(unittest.TestCase):
    def test_known_agent_id(self):
        b = sample()
        self.assertEqual(MODULE.expected_agent(b["task_id"], b["base_sha"]),
                         b["lock"]["cursor_agent_id"])

    def test_consistent_snapshot_never_authorizes(self):
        r = MODULE.validate(sample())
        self.assertEqual(r["status"], "CONSISTENT_FOR_REVIEW")
        self.assertFalse(r["execution_authorized"])
        self.assertFalse(r["merge_authorized"])

    def test_stale_head_blocks(self):
        b = sample()
        b["head_sha"] = "b" * 40
        self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_untrusted_lock_blocks(self):
        b = sample()
        b["lock"]["author"] = "roelofgootjesgit"
        self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_wrong_run_or_unfinished_blocks(self):
        for field, value in (("id", "run-other"), ("status", "CANCELLED")):
            with self.subTest(field=field):
                b = sample()
                b["run"][field] = value
                self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_missing_result_link_blocks(self):
        b = sample()
        del b["result"]["source"]
        self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_failed_or_duplicate_check_blocks(self):
        b = sample()
        b["checks"][0]["conclusion"] = "failure"
        self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")
        b = sample()
        b["checks"].append(dict(b["checks"][0]))
        self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_edited_or_changes_requested_review_blocks(self):
        for field, value in (("edited", True), ("verdict", "REQUEST_CHANGES")):
            with self.subTest(field=field):
                b = sample()
                b["review"][field] = value
                self.assertEqual(MODULE.validate(b)["status"], "BLOCKED")

    def test_empty_or_malformed_input_blocks(self):
        for value in (None, [], {}, {"task_id": "../x", "head_sha": "abc"}):
            with self.subTest(value=value):
                self.assertEqual(MODULE.validate(value)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
