#!/usr/bin/env python3
"""Fail-closed agent PR path-policy checker (PHASE-B-001).

Trusted inputs only: changed filenames (metadata), task manifest text from the
PR *base* SHA, and declared linkage fields. Never reads PR-head file contents,
patches, or diffs.

Exit codes:
  0 — pass (non-agent PR skipped, or agent PR within policy)
  1 — fail closed (deny, missing/invalid metadata, incomplete file list)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable, Sequence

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

# Soft upper bound; oversized lists fail closed (DoS / truncation risk).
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
    if not TASK_ID_RE.match(task_id):
        raise PathPolicyError(f"invalid task_id: {task_id!r}")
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


def validate_changed_filenames(
    filenames: Sequence[str],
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
        if len(filenames) != expected_count:
            raise PathPolicyError(
                f"filename list length {len(filenames)} != changed_files={expected_count} "
                "(incomplete pagination or malformed Files API response)"
            )
    if len(filenames) > MAX_CHANGED_FILES:
        raise PathPolicyError(
            f"filename list length {len(filenames)} exceeds hard cap {MAX_CHANGED_FILES}"
        )
    out: list[str] = []
    seen: set[str] = set()
    for raw in filenames:
        if not isinstance(raw, str) or not raw.strip():
            raise PathPolicyError("malformed filename entry (empty/non-string)")
        n = normalize_path(raw)
        if n in seen:
            continue
        seen.add(n)
        out.append(n)
    return out


def evaluate_agent_paths(
    filenames: Sequence[str],
    *,
    allowed_paths: Sequence[str],
) -> None:
    denied = [p for p in filenames if is_denied_path(p)]
    if denied:
        raise PathPolicyError(
            "hard denylist hit (cannot be overridden by allowed_paths): "
            + ", ".join(denied)
        )
    outside = [p for p in filenames if not path_allowed(p, allowed_paths)]
    if outside:
        raise PathPolicyError(
            "paths outside task allowed_paths: " + ", ".join(outside)
        )


def load_filenames_json(path: Path) -> list[str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise PathPolicyError("filenames JSON must be a list")
    out: list[str] = []
    for item in raw:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and "filename" in item:
            # Files API objects: consume only filename
            fn = item.get("filename")
            if not isinstance(fn, str):
                raise PathPolicyError("Files API object missing string filename")
            out.append(fn)
        else:
            raise PathPolicyError("malformed filenames JSON entry")
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--mode",
        choices=("agent", "auto", "non-agent"),
        default="auto",
        help="agent=enforce policy; non-agent=skip; auto=detect via marker/label signal",
    )
    p.add_argument(
        "--filenames-json",
        type=Path,
        help="JSON list of filenames or Files API objects (filename only used)",
    )
    p.add_argument(
        "--filename",
        action="append",
        default=[],
        help="Changed filename (repeatable)",
    )
    p.add_argument(
        "--expected-count",
        type=int,
        default=None,
        help="PR changed_files count; must match filename list length",
    )
    p.add_argument(
        "--task-id",
        default=None,
        help="Task ID from owner/run metadata (not from PR author identity)",
    )
    p.add_argument(
        "--pr-body",
        default="",
        help="PR body text (for <!-- agent-loop:task ... --> marker only)",
    )
    p.add_argument(
        "--pr-body-file",
        type=Path,
        default=None,
        help="Read PR body from file (preferred; avoids shell interpolation)",
    )
    p.add_argument(
        "--has-agent-task-label",
        action="store_true",
        help="True when PR has label agent:task (metadata signal)",
    )
    p.add_argument(
        "--manifest-file",
        type=Path,
        help="Task manifest path read from trusted base checkout",
    )
    p.add_argument(
        "--pr-base-sha",
        default=None,
        help="github.event.pull_request.base.sha (full 40-char)",
    )
    return p


def resolve_task_id(
    *,
    mode: str,
    explicit_task_id: str | None,
    pr_body: str,
    has_agent_task_label: bool,
) -> str | None:
    marker_id = parse_task_id_from_marker(pr_body)
    if mode == "non-agent":
        return None
    if mode == "agent":
        tid = explicit_task_id or marker_id
        if not tid:
            raise PathPolicyError(
                "agent mode requires task_id via --task-id or PR body marker "
                "(do not infer from PR author / user.login)"
            )
        return tid
    # auto
    if explicit_task_id or marker_id or has_agent_task_label:
        tid = explicit_task_id or marker_id
        if not tid:
            raise PathPolicyError(
                "agent:task label present but task_id missing "
                "(provide marker or --task-id; never use PR author identity)"
            )
        return tid
    return None


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        names: list[str] = list(args.filename)
        if args.filenames_json is not None:
            names.extend(load_filenames_json(args.filenames_json))
        filenames = validate_changed_filenames(
            names, expected_count=args.expected_count
        )

        pr_body = args.pr_body or ""
        if args.pr_body_file is not None:
            pr_body = args.pr_body_file.read_text(encoding="utf-8")
        task_id = resolve_task_id(
            mode=args.mode,
            explicit_task_id=args.task_id,
            pr_body=pr_body,
            has_agent_task_label=bool(args.has_agent_task_label),
        )
        if task_id is None:
            print(
                "agent-path-policy: SKIP — not an agent task PR "
                "(no task marker / agent:task label / --task-id). "
                "Phase A note: PRs may open under the owner account; "
                "classification uses task/run metadata only."
            )
            return 0

        if args.manifest_file is None:
            raise PathPolicyError("agent task PR requires --manifest-file from base SHA")
        if not args.manifest_file.is_file():
            raise PathPolicyError(
                f"task manifest not found on base: {args.manifest_file}"
            )
        manifest = parse_task_manifest(
            args.manifest_file.read_text(encoding="utf-8"),
            expect_task_id=task_id,
        )
        if args.pr_base_sha:
            if not BASE_SHA_RE.match(args.pr_base_sha):
                raise PathPolicyError("pr-base-sha must be full 40-char lowercase hex")
            if args.pr_base_sha != manifest.base_sha:
                raise PathPolicyError(
                    f"stale/mismatched base_sha: PR base {args.pr_base_sha} != "
                    f"manifest {manifest.base_sha}"
                )

        evaluate_agent_paths(filenames, allowed_paths=manifest.allowed_paths)
        print(
            f"agent-path-policy: PASS task_id={manifest.task_id} "
            f"files={len(filenames)} base_sha={manifest.base_sha}"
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
