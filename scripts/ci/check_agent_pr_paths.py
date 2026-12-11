#!/usr/bin/env python3
"""Fail-closed agent PR path-policy checker (PHASE-B-001).

Trusted inputs only: changed-path metadata (filename + previous_filename),
task manifest text from the PR *base* tree, and declared linkage fields.
Never reads PR-head file contents, patches, or diffs.

Policy:
  1. Hard denylist applies to **every** PR (signals cannot loosen it).
  2. Agent signals (task marker, agent:task label, head.ref starting with
     ``cursor/``) additionally require a base-tree task manifest and
     ``allowed_paths`` enforcement. Signals may only make policy stricter.
  3. Classification never uses PR ``user.login`` / event actor (Phase A:
     Cursor commits may appear under the owner account).

Exit codes:
  0 — pass
  1 — fail closed
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

DENY_PREFIXES: tuple[str, ...] = (
    ".github/",
    ".cursor/",
    ".claude/",
    ".codex/",
    ".windsurf/",
)

DENY_EXACT: frozenset[str] = frozenset(
    {
        "AGENTS.md",
        "CLAUDE.md",
        "CODEX.md",
        "GEMINI.md",
    }
)

DENY_GLOB_ROOT_AGENTS = re.compile(r"^AGENTS\.[^/]+$")

TASK_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{1,63}$")
TASK_MARKER_RE = re.compile(
    r"<!--\s*agent-loop:task\b([^>]*)-->",
    re.IGNORECASE,
)
TASK_ID_ATTR_RE = re.compile(
    r"\b(?:task_id|id|task)\s*=\s*([A-Za-z0-9._-]+)",
    re.IGNORECASE,
)
FIELD_RE = re.compile(
    r"^\*\*(?P<key>[a-z0-9_]+):\*\*\s*(?P<value>.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
ALLOWED_PATHS_BLOCK_RE = re.compile(
    r"^\*\*allowed_paths:\*\*\s*\n(?P<body>(?:-\s+.+\n?)+)",
    re.IGNORECASE | re.MULTILINE,
)
BASE_SHA_RE = re.compile(r"^[0-9a-f]{40}$")

MAX_CHANGED_FILES = 500


class PathPolicyError(Exception):
    """Fail-closed policy violation or incomplete inputs."""


@dataclass(frozen=True)
class TaskManifest:
    task_id: str
    base_sha: str
    allowed_paths: tuple[str, ...]


def normalize_path(path: str) -> str:
    p = str(path or "").strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def is_denied_path(path: str) -> bool:
    n = normalize_path(path)
    if not n:
        return True
    if n in DENY_EXACT:
        return True
    if DENY_GLOB_ROOT_AGENTS.match(n):
        return True
    for prefix in DENY_PREFIXES:
        if n == prefix.rstrip("/") or n.startswith(prefix):
            return True
    return False


def path_allowed(path: str, allowed: Sequence[str]) -> bool:
    n = normalize_path(path)
    for raw in allowed:
        a = normalize_path(raw)
        if not a:
            continue
        if a.endswith("/**"):
            root = a[:-3].rstrip("/")
            if n == root or n.startswith(root + "/"):
                return True
            continue
        if a.endswith("/*"):
            root = a[:-2].rstrip("/")
            pure = PurePosixPath(n)
            if root == "" or pure.parent.as_posix() == root:
                return True
            continue
        if n == a:
            return True
    return False


def parse_task_id_from_marker(text: str) -> str | None:
    m = TASK_MARKER_RE.search(text or "")
    if not m:
        return None
    attrs = m.group(1) or ""
    am = TASK_ID_ATTR_RE.search(attrs)
    if not am:
        return None
    tid = am.group(1).strip()
    if not TASK_ID_RE.match(tid):
        raise PathPolicyError(f"invalid task_id in agent-loop marker: {tid!r}")
    return tid


def validate_task_id(task_id: str) -> str:
    tid = str(task_id or "").strip()
    if not TASK_ID_RE.match(tid):
        raise PathPolicyError(f"invalid task_id: {tid!r}")
    return tid


def parse_task_manifest(text: str, *, expect_task_id: str | None = None) -> TaskManifest:
    if not text or not str(text).strip():
        raise PathPolicyError("empty task manifest")

    fields: dict[str, str] = {}
    for m in FIELD_RE.finditer(text):
        key = m.group("key").strip().lower()
        val = m.group("value").strip().strip("`")
        fields[key] = val

    task_id = fields.get("task_id")
    if not task_id:
        raise PathPolicyError("manifest missing task_id")
    task_id = validate_task_id(task_id)
    if expect_task_id is not None and task_id != expect_task_id:
        raise PathPolicyError(
            f"manifest task_id {task_id!r} != expected {expect_task_id!r}"
        )

    base_sha = fields.get("base_sha")
    if not base_sha or not BASE_SHA_RE.match(base_sha):
        raise PathPolicyError("manifest missing or invalid base_sha (need full 40-char)")

    block = ALLOWED_PATHS_BLOCK_RE.search(text)
    if not block:
        raise PathPolicyError("manifest missing allowed_paths list")
    allowed: list[str] = []
    for line in block.group("body").splitlines():
        line = line.strip()
        if not line.startswith("-"):
            continue
        item = line[1:].strip().strip("`")
        if item:
            allowed.append(normalize_path(item))
    if not allowed:
        raise PathPolicyError("manifest allowed_paths is empty")

    return TaskManifest(task_id=task_id, base_sha=base_sha, allowed_paths=tuple(allowed))


def load_files_api_entries(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise PathPolicyError("filenames JSON must be a list")
    out: list[dict[str, Any]] = []
    for item in raw:
        if isinstance(item, str):
            out.append({"filename": item})
            continue
        if not isinstance(item, dict) or "filename" not in item:
            raise PathPolicyError("malformed Files API entry")
        fn = item.get("filename")
        if not isinstance(fn, str) or not fn.strip():
            raise PathPolicyError("malformed filename")
        entry: dict[str, Any] = {"filename": fn}
        prev = item.get("previous_filename")
        if prev is not None:
            if not isinstance(prev, str) or not prev.strip():
                raise PathPolicyError("malformed previous_filename")
            entry["previous_filename"] = prev
        out.append(entry)
    return out


def paths_from_entries(
    entries: Sequence[dict[str, Any]],
    *,
    expected_count: int | None,
) -> list[str]:
    if expected_count is not None:
        if expected_count < 0:
            raise PathPolicyError("negative changed_files count")
        if expected_count > MAX_CHANGED_FILES:
            raise PathPolicyError(
                f"changed_files count {expected_count} exceeds hard cap {MAX_CHANGED_FILES}"
            )
        if len(entries) != expected_count:
            raise PathPolicyError(
                f"Files API entry count {len(entries)} != changed_files={expected_count} "
                "(incomplete pagination or malformed response)"
            )
    if len(entries) > MAX_CHANGED_FILES:
        raise PathPolicyError(
            f"Files API entry count {len(entries)} exceeds hard cap {MAX_CHANGED_FILES}"
        )

    paths: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        for key in ("filename", "previous_filename"):
            raw = entry.get(key)
            if raw is None:
                continue
            n = normalize_path(str(raw))
            if not n:
                raise PathPolicyError(f"malformed {key}")
            if n not in seen:
                seen.add(n)
                paths.append(n)
    return paths


def evaluate_denylist(paths: Sequence[str]) -> None:
    denied = [p for p in paths if is_denied_path(p)]
    if denied:
        raise PathPolicyError(
            "hard denylist hit (cannot be overridden by allowed_paths or missing agent markers): "
            + ", ".join(denied)
        )


def evaluate_allowlist(paths: Sequence[str], allowed_paths: Sequence[str]) -> None:
    outside = [p for p in paths if not path_allowed(p, allowed_paths)]
    if outside:
        raise PathPolicyError(
            "paths outside task allowed_paths: " + ", ".join(outside)
        )


def assert_manifest_base_is_ancestor(
    manifest_base_sha: str,
    pr_base_sha: str,
    *,
    git_cwd: Path,
) -> None:
    if not BASE_SHA_RE.match(manifest_base_sha) or not BASE_SHA_RE.match(pr_base_sha):
        raise PathPolicyError("base SHAs must be full 40-char lowercase hex")
    if manifest_base_sha == pr_base_sha:
        # Equal is a valid ancestor relationship, but a manifest committed *after*
        # that SHA cannot exist in that exact tree. Callers that need the file
        # present should use a descendant PR base; equality is still accepted
        # only when the file exists (workflow checks existence separately).
        return
    proc = subprocess.run(
        ["git", "merge-base", "--is-ancestor", manifest_base_sha, pr_base_sha],
        cwd=str(git_cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise PathPolicyError(
            f"manifest base_sha {manifest_base_sha} is not an ancestor of "
            f"PR base {pr_base_sha} (stale/mismatched task base)"
        )


def agent_signals_present(
    *,
    explicit_task_id: str | None,
    pr_body: str,
    has_agent_task_label: bool,
    head_ref: str | None,
) -> bool:
    if explicit_task_id or parse_task_id_from_marker(pr_body) or has_agent_task_label:
        return True
    ref = (head_ref or "").strip()
    return ref.startswith("cursor/")


def resolve_task_id(
    *,
    explicit_task_id: str | None,
    pr_body: str,
    has_agent_task_label: bool,
    head_ref: str | None,
    require_agent: bool,
) -> str | None:
    marker_id = parse_task_id_from_marker(pr_body)
    signals = agent_signals_present(
        explicit_task_id=explicit_task_id,
        pr_body=pr_body,
        has_agent_task_label=has_agent_task_label,
        head_ref=head_ref,
    )
    if not signals and not require_agent:
        return None
    tid = explicit_task_id or marker_id
    if not tid:
        raise PathPolicyError(
            "agent task signal present (marker/label/cursor/* branch) but task_id missing; "
            "do not infer from PR author / user.login"
        )
    return validate_task_id(tid)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--mode",
        choices=("auto", "agent"),
        default="auto",
        help="auto=denylist always + allowlist when agent signals; agent=require signals",
    )
    p.add_argument("--filenames-json", type=Path, help="Files API JSON list")
    p.add_argument("--filename", action="append", default=[], help="Changed filename")
    p.add_argument(
        "--expected-count",
        type=int,
        default=None,
        help="PR changed_files count; must match Files API entry count",
    )
    p.add_argument("--task-id", default=None, help="Task ID from run metadata")
    p.add_argument("--pr-body", default="", help="PR body text")
    p.add_argument("--pr-body-file", type=Path, default=None)
    p.add_argument("--has-agent-task-label", action="store_true")
    p.add_argument(
        "--head-ref",
        default=None,
        help="pull_request.head.ref (cursor/* is an agent signal; not author identity)",
    )
    p.add_argument("--manifest-file", type=Path)
    p.add_argument("--pr-base-sha", default=None)
    p.add_argument(
        "--git-cwd",
        type=Path,
        default=None,
        help="Repo cwd for ancestor checks (base checkout)",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        entries: list[dict[str, Any]] = [{"filename": f} for f in args.filename]
        if args.filenames_json is not None:
            entries.extend(load_files_api_entries(args.filenames_json))
        paths = paths_from_entries(entries, expected_count=args.expected_count)

        # 1) Denylist always — markers/labels cannot skip this.
        evaluate_denylist(paths)

        pr_body = args.pr_body or ""
        if args.pr_body_file is not None:
            pr_body = args.pr_body_file.read_text(encoding="utf-8")

        if args.task_id:
            validate_task_id(args.task_id)

        task_id = resolve_task_id(
            explicit_task_id=args.task_id,
            pr_body=pr_body,
            has_agent_task_label=bool(args.has_agent_task_label),
            head_ref=args.head_ref,
            require_agent=(args.mode == "agent"),
        )
        if task_id is None:
            print(
                f"agent-path-policy: PASS denylist-only files={len(paths)} "
                "(no agent signals; allowlist not applied). "
                "Phase A note: PRs may open under the owner account; "
                "classification uses task/run metadata / cursor/* ref only."
            )
            return 0

        if args.manifest_file is None:
            raise PathPolicyError("agent task PR requires --manifest-file from base tree")
        if not args.manifest_file.is_file():
            raise PathPolicyError(
                f"task manifest not found on base: {args.manifest_file}"
            )
        manifest = parse_task_manifest(
            args.manifest_file.read_text(encoding="utf-8"),
            expect_task_id=task_id,
        )
        if not args.pr_base_sha or not BASE_SHA_RE.match(args.pr_base_sha):
            raise PathPolicyError("agent mode requires --pr-base-sha (full 40-char)")
        git_cwd = args.git_cwd or Path.cwd()
        assert_manifest_base_is_ancestor(
            manifest.base_sha, args.pr_base_sha, git_cwd=git_cwd
        )

        evaluate_allowlist(paths, manifest.allowed_paths)
        print(
            f"agent-path-policy: PASS task_id={manifest.task_id} "
            f"files={len(paths)} manifest_base_sha={manifest.base_sha} "
            f"pr_base_sha={args.pr_base_sha}"
        )
        return 0
    except PathPolicyError as exc:
        print(f"agent-path-policy: FAIL — {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"agent-path-policy: FAIL — malformed JSON: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
