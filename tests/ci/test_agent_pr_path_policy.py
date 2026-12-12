"""PHASE-B-001 — unit tests for agent path-policy checker (repair round 1)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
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
assert_manifest_base_is_ancestor = _c.assert_manifest_base_is_ancestor
evaluate_allowlist = _c.evaluate_allowlist
evaluate_denylist = _c.evaluate_denylist
is_denied_path = _c.is_denied_path
main = _c.main
parse_task_id_from_marker = _c.parse_task_id_from_marker
parse_task_manifest = _c.parse_task_manifest
path_allowed = _c.path_allowed
paths_from_entries = _c.paths_from_entries

SAMPLE_MANIFEST = """# PHASE-DEMO — sample

**task_id:** PHASE-DEMO
**parent_task_id:** null
**status:** READY_FOR_MANUAL_PICKUP
**base_ref:** main
**base_sha:** {base_sha}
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
**idempotency_key:** PHASE-DEMO:{base_sha}
"""


def _git(cwd: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=str(cwd), text=True).strip()


def _init_repo(tmp_path: Path) -> tuple[Path, str, str]:
    """Create parent commit P and child M that adds the manifest; return (repo, P, M)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "README").write_text("root\n", encoding="utf-8")
    _git(repo, "add", "README")
    _git(repo, "commit", "-m", "parent")
    parent = _git(repo, "rev-parse", "HEAD")
    tasks = repo / "docs" / "agent-loop" / "tasks"
    tasks.mkdir(parents=True)
    (tasks / "PHASE-DEMO.md").write_text(
        SAMPLE_MANIFEST.format(base_sha=parent), encoding="utf-8"
    )
    _git(repo, "add", "docs/agent-loop/tasks/PHASE-DEMO.md")
    _git(repo, "commit", "-m", "add manifest")
    child = _git(repo, "rev-parse", "HEAD")
    return repo, parent, child


def test_checker_and_workflow_files_exist() -> None:
    assert CHECKER.is_file()
    assert WORKFLOW.is_file()
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request_target" in text
    assert "previous_filename" in text
    assert "fetch-depth: 0" in text
    assert "contents: write" not in text


def test_hard_denylist_paths() -> None:
    assert is_denied_path(".github/workflows/ci.yml")
    assert is_denied_path("AGENTS.md")
    assert is_denied_path(".cursor/rules/x.mdc")
    assert not is_denied_path("docs/agent-loop/pilot-glossary.md")


def test_denylist_overrides_allowlist() -> None:
    with pytest.raises(PathPolicyError, match="hard denylist"):
        evaluate_denylist([".github/workflows/agent-path-policy.yml"])


def test_unmarked_github_path_fails(tmp_path: Path) -> None:
    """Denylist applies even without agent marker/label (Claude B1)."""
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps([{"filename": ".github/workflows/ci.yml"}]),
        encoding="utf-8",
    )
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
    assert rc == 1


def test_unmarked_docs_path_passes_denylist_only(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(json.dumps([{"filename": "docs/x.md"}]), encoding="utf-8")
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


def test_rename_from_denied_path_fails(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps(
            [
                {
                    "filename": "docs/agent-loop/moved.md",
                    "previous_filename": "AGENTS.md",
                }
            ]
        ),
        encoding="utf-8",
    )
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
    assert rc == 1


def test_paths_from_entries_include_previous_filename() -> None:
    paths = paths_from_entries(
        [
            {
                "filename": "docs/new.md",
                "previous_filename": ".github/workflows/ci.yml",
            }
        ],
        expected_count=1,
    )
    assert "docs/new.md" in paths
    assert ".github/workflows/ci.yml" in paths


def test_pagination_count_mismatch_fail() -> None:
    with pytest.raises(PathPolicyError, match="changed_files"):
        paths_from_entries([{"filename": "a.md"}], expected_count=2)


def test_empty_and_oversized_lists_fail() -> None:
    with pytest.raises(PathPolicyError, match="hard cap"):
        paths_from_entries(
            [{"filename": "x.md"}], expected_count=MAX_CHANGED_FILES + 1
        )


def test_manifest_ancestor_flow(tmp_path: Path) -> None:
    repo, parent, child = _init_repo(tmp_path)
    assert_manifest_base_is_ancestor(parent, child, git_cwd=repo)
    with pytest.raises(PathPolicyError, match="not an ancestor"):
        assert_manifest_base_is_ancestor(child, parent, git_cwd=repo)

    man = repo / "docs" / "agent-loop" / "tasks" / "PHASE-DEMO.md"
    body = tmp_path / "body.txt"
    body.write_text("<!-- agent-loop:task id=PHASE-DEMO -->", encoding="utf-8")
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps([{"filename": "docs/agent-loop/pilot-glossary.md"}]),
        encoding="utf-8",
    )
    # PR base is child (has manifest); manifest.base_sha is parent ancestor.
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
            child,
            "--pr-body-file",
            str(body),
            "--git-cwd",
            str(repo),
        ]
    )
    assert rc == 0


def test_stale_non_ancestor_base_fails(tmp_path: Path) -> None:
    repo, parent, child = _init_repo(tmp_path)
    # Unrelated SHA
    other = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    man = repo / "docs" / "agent-loop" / "tasks" / "PHASE-DEMO.md"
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
            other,
            "--pr-body-file",
            str(body),
            "--git-cwd",
            str(repo),
        ]
    )
    assert rc == 1


def test_cursor_branch_without_task_id_fails(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(
        json.dumps([{"filename": "docs/agent-loop/pilot-glossary.md"}]),
        encoding="utf-8",
    )
    rc = main(
        [
            "--mode",
            "auto",
            "--filenames-json",
            str(files),
            "--expected-count",
            "1",
            "--head-ref",
            "cursor/phase-b-001-path-policy-0189",
        ]
    )
    assert rc == 1


def test_agent_label_without_task_id_fails(tmp_path: Path) -> None:
    files = tmp_path / "files.json"
    files.write_text(json.dumps([{"filename": "docs/x.md"}]), encoding="utf-8")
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


def test_parse_manifest_and_marker() -> None:
    sha = "dd083a70cedb2dcf3ebc0e095b99ef3e953b3651"
    m = parse_task_manifest(
        SAMPLE_MANIFEST.format(base_sha=sha), expect_task_id="PHASE-DEMO"
    )
    assert m.task_id == "PHASE-DEMO"
    assert m.base_sha == sha
    assert parse_task_id_from_marker("<!-- agent-loop:task id=PHASE-DEMO -->") == (
        "PHASE-DEMO"
    )


def test_outside_allowed_paths_rejected() -> None:
    with pytest.raises(PathPolicyError, match="outside task allowed_paths"):
        evaluate_allowlist(
            ["quantbuild/README.md"],
            ["docs/agent-loop/pilot-glossary.md"],
        )


def test_malformed_filenames_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"filename":"x"}', encoding="utf-8")
    rc = main(["--mode", "auto", "--filenames-json", str(bad)])
    assert rc == 1
