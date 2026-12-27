#!/usr/bin/env python3
"""Read-only consistency check for an exported QuantMetrics pilot evidence bundle.

This program does not query services or authenticate the supplied evidence.
It never authorizes a run or merge.
"""
import argparse
import hashlib
import json
import re
import sys
import uuid
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}\Z")
TASK = re.compile(r"[A-Z0-9][A-Z0-9-]{2,63}\Z")
RUN = re.compile(r"run-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
REQUIRED_CHECKS = ("test-and-demo", "agent-path-policy")


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def expected_agent(task_id, base_sha):
    """Match the SHA-256 / UUID conversion in agent-cursor-intake.yml."""
    if not matches(TASK, task_id) or not matches(SHA, base_sha):
        raise ValueError("Invalid task ID or base SHA")
    digest = hashlib.sha256(f"{task_id}|{base_sha}".encode("utf-8")).hexdigest()
    return f"bc-{uuid.UUID(hex=digest[:32], version=4)}"


def obj(value):
    return value if isinstance(value, dict) else {}


def has_source(value):
    return isinstance(value, str) and bool(value.strip())


def validate(bundle):
    """Return advisory findings for a single snapshot. Missing evidence blocks."""
    b = obj(bundle)
    errors = []
    task, base, head = b.get("task_id"), b.get("base_sha"), b.get("head_sha")
    if not matches(TASK, task) or not matches(SHA, base) or not matches(SHA, head):
        errors.append("A full task ID, base SHA and current head SHA are required.")
    try:
        agent = expected_agent(task, base)
    except ValueError:
        agent = None

    lock, run, result = (obj(b.get(k)) for k in ("lock", "run", "result"))
    marker = f"<!-- agent-loop:cursor-lock task_id={task} base_sha={base} -->"
    if lock.get("author") != "github-actions[bot]" or lock.get("first_line") != marker:
        errors.append("The bot-authored lock marker does not match the task and base.")
    if not agent or lock.get("cursor_agent_id") != agent or lock.get("status") != "ACCEPTED":
        errors.append("The accepted lock or deterministic agent ID does not match.")
    run_id = lock.get("run_id")
    if not matches(RUN, run_id):
        errors.append("The lock lacks a valid exact run ID.")
    if not agent or run.get("agentId") != agent or not run_id or run.get("id") != run_id:
        errors.append("The Cursor run record does not match the lock.")
    if run.get("status") != "FINISHED":
        errors.append("The Cursor run is not confirmed FINISHED.")
    if (not agent or result.get("agent_id") != agent or not run_id
            or result.get("run_id") != run_id or not matches(SHA, head)
            or result.get("implemented_sha") != head or not has_source(result.get("source"))):
        errors.append("A sourced result must link the exact run to the current PR head.")

    checks = b.get("checks")
    if not isinstance(checks, list):
        checks = []
    for name in REQUIRED_CHECKS:
        current = [obj(c) for c in checks if obj(c).get("name") == name
                   and obj(c).get("head_sha") == head]
        if len(current) != 1 or current[0].get("status") != "completed" or current[0].get("conclusion") != "success":
            errors.append(f"Exactly one successful current-head check is required for {name}.")

    review = obj(b.get("review"))
    if (not matches(SHA, head) or review.get("reviewed_sha") != head
            or review.get("verdict") != "APPROVE" or review.get("edited") is not False
            or not has_source(review.get("source"))):
        errors.append("An unedited, sourced APPROVE for the current head is missing.")
    return {"status": "BLOCKED" if errors else "CONSISTENT_FOR_REVIEW",
            "findings": errors, "execution_authorized": False,
            "merge_authorized": False,
            "limitations": "Offline consistency only. Verify source authenticity, scope and permissions separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", help="JSON file or - for stdin")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.bundle == "-" else Path(args.bundle).read_text(encoding="utf-8")
        report = validate(json.loads(raw))
    except (OSError, ValueError, TypeError) as exc:
        print(f"Invalid evidence bundle: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "CONSISTENT_FOR_REVIEW" else 1


if __name__ == "__main__":
    sys.exit(main())
