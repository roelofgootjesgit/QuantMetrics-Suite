"""PHASE-B-001 — unit tests for agent path-policy checker."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "ci" / "check_agent_pr_paths.py"
WORKFLOW = ROOT / ".github" / "workflows" / "agent-path-policy.yml"


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_agent_pr_paths", CHECKER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_c = _load_checker()
MAX_CHANGED_FILES = _c.MAX_CHANGED_FILES
PathPolicyError = _c.PathPolicyError
evaluate_agent_paths = _c.evaluate_agent_paths
is_denied_path = _c.is_denied_path
main = _c.main
parse_task_id_from_marker = _c.parse_task_id_from_marker
parse_task_manifest = _c.parse_task_manifest
path_allowed = _c.path_allowed
validate_changed_filenames = _c.validate_changed_filenames

SAMPLE_MANIFEST = """# PHASE-DEMO — sample

**task_id:** PHASE-DEMO
**parent_task_id:** null
**status:** READY_FOR_MANUAL_PICKUP
**base_ref:** main
**base_sha:** dd083a70cedb2dcf3ebc0e095b99ef3e953b3651
**risk_class:** LOW
**objective:** demo
**why:** demo
**sources:** none
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
- `docs/agent-loop/notes.md`
**excluded_actions:**
- Do not merge.
**acceptance_criteria:**
1. ok
**required_tests:** none
**deliverables:** one file
**review_required:** true
**owner_decisions:** none
**max_repair_rounds:** 2
**idempotency_key:** PHASE-DEMO:dd083a70cedb2dcf3ebc0e095b99ef3e953b3651
"""


def test_checker_and_workflow_files_exist() -> None:
    assert CHECKER.is_file()
    assert WORKFLOW.is_file()
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request_target" in text
    assert "permissions:" in text
    assert "contents: write" not in text
    assert "name: agent-path-policy" in text
    assert "persist-credentials: false" in text


def test_hard_denylist_paths() -> None:
    assert is_denied_path(".github/workflows/ci.yml")
    assert is_denied_path("AGENTS.md")
    assert is_denied_path("AGENTS.local.md")
    assert is_denied_path(".cursor/rules/x.mdc")
    assert is_denied_path(".claude/settings.json")
    assert is_denied_path("CLAUDE.md")
    assert is_denied_path("CODEX.md")
    assert is_denied_path("GEMINI.md")
    assert not is_denied_path("docs/agent-loop/pilot-glossary.md")


def test_allowed_paths_exact_and_glob() -> None:
    assert path_allowed("docs/a.md", ["docs/a.md"])
    assert path_allowed("docs/x/y.md", ["docs/**"])
    assert not path_allowed("src/x.py", ["docs/**"])


def test_denylist_overrides_allowlist() -> None:
    with pytest.raises(PathPolicyError, match="hard denylist"):
        evaluate_agent_paths(
            [".github/workflows/agent-path-policy.yml"],
            allowed_paths=[".github/workflows/agent-path-policy.yml"],
        )


def test_outside_allowed_paths_rejected() -> None:
    with pytest.raises(PathPolicyError, match="outside task allowed_paths"):
        evaluate_agent_paths(
            ["quantbuild/README.md"],
            allowed_paths=["docs/agent-loop/pilot-glossary.md"],
        )


def test_allowed_path_passes() -> None:
    evaluate_agent_paths(
        ["docs/agent-loop/pilot-glossary.md"],
        allowed_paths=["docs/agent-loop/pilot-glossary.md"],
    )


def test_parse_manifest_and_marker(tmp_path: Path) -> None:
    m = parse_task_manifest(SAMPLE_MANIFEST, expect_task_id="PHASE-DEMO")
    assert m.task_id == "PHASE-DEMO"
    assert m.base_sha == "dd083a70cedb2dcf3ebc0e095b99ef3e953b3651"
    assert "docs/agent-loop/pilot-glossary.md" in m.allowed_paths
    tid = parse_task_id_from_marker(
        "hello <!-- agent-loop:task id=PHASE-DEMO --> world"
    )
    assert tid == "PHASE-DEMO"


def test_missing_manifest_fields_fail() -> None:
    with pytest.raises(PathPolicyError, match="missing task_id"):
        parse_task_manifest("**base_sha:** dd083a70cedb2dcf3ebc0e095b99ef3e953b3651\n")
    with pytest.raises(PathPolicyError, match="base_sha"):
        parse_task_manifest("**task_id:** PHASE-DEMO\n**allowed_paths:**\n- `a.md`\n")
    with pytest.raises(PathPolicyError, match="allowed_paths"):
        parse_task_manifest(
            "**task_id:** PHASE-DEMO\n"
            "**base_sha:** dd083a70cedb2dcf3ebc0e095b99ef3e953b3651\n"
        )


def test_stale_base_sha_fail(tmp_path: Path) -> None:
    man = tmp_path / "PHASE-DEMO.md"
    man.write_text(SAMPLE_MANIFEST, encoding="utf-8")
    body = tmp_path / "body.txt"
    body.write_text("<!-- agent-loop:task id=PHASE-DEMO -->", encoding="utf-8")
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps([{"filename": "docs/agent-loop/pilot-glossary.md"}]),
        encoding="utf-8",
    )
    rc = main(
        [
            "--mode",
            "agent",
            "--task-id",
            "PHASE-DEMO",
            "--manifest-file",
            str(man),
            "--filenames-json",
            str(files),
            "--expected-count",
            "1",
            "--pr-base-sha",
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "--pr-body-file",
            str(body),
        ]
    )
    assert rc == 1


def test_pagination_count_mismatch_fail() -> None:
    with pytest.raises(PathPolicyError, match="changed_files"):
        validate_changed_filenames(["a.md"], expected_count=2)


def test_empty_and_oversized_lists_fail() -> None:
    with pytest.raises(PathPolicyError, match="hard cap"):
        validate_changed_filenames(
            ["x.md"], expected_count=MAX_CHANGED_FILES + 1
        )
    with pytest.raises(PathPolicyError, match="malformed filename"):
        validate_changed_filenames([""], expected_count=1)


def test_non_agent_skip(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(json.dumps(["docs/x.md"]), encoding="utf-8")
    rc = main(
        [
            "--mode",
            "auto",
            "--filenames-json",
            str(files),
            "--expected-count",
            "1",
        ]
    )
    assert rc == 0


def test_agent_label_without_task_id_fails(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(json.dumps(["docs/x.md"]), encoding="utf-8")
    rc = main(
        [
            "--mode",
            "auto",
            "--filenames-json",
            str(files),
            "--expected-count",
            "1",
            "--has-agent-task-label",
        ]
    )
    assert rc == 1


def test_end_to_end_pass(tmp_path: Path) -> None:
    man = tmp_path / "PHASE-DEMO.md"
    man.write_text(SAMPLE_MANIFEST, encoding="utf-8")
    body = tmp_path / "body.txt"
    body.write_text("<!-- agent-loop:task id=PHASE-DEMO -->", encoding="utf-8")
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps([{"filename": "docs/agent-loop/pilot-glossary.md"}]),
        encoding="utf-8",
    )
    rc = main(
        [
            "--mode",
            "auto",
            "--task-id",
            "PHASE-DEMO",
            "--manifest-file",
            str(man),
            "--filenames-json",
            str(files),
            "--expected-count",
            "1",
            "--pr-base-sha",
            "dd083a70cedb2dcf3ebc0e095b99ef3e953b3651",
            "--pr-body-file",
            str(body),
            "--has-agent-task-label",
        ]
    )
    assert rc == 0


def test_malformed_filenames_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"filename":"x"}', encoding="utf-8")
    rc = main(["--mode", "non-agent", "--filenames-json", str(bad)])
    assert rc == 1
