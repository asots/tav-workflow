#!/usr/bin/env python3
"""Opt-in PreToolUse guardrail enforcing TAV `coordination.owned_write_paths`.

Reads a Claude Code PreToolUse JSON payload from stdin and checks file-editing
tool calls (`Edit`, `Write`, `MultiEdit`, `NotebookEdit`) against the active
`.tav/state*.json` ownership scope.

Opt-in behavior:
- Does nothing (exit 0) when disabled, when the tool is not a file-edit tool,
  or when the repository has no active `.tav/state*.json` with `owned_write_paths`.
- Exits 2 (blocking the tool call with a stderr diagnostic) when an edit targets
  a path outside `owned_write_paths`, when `TAV_SESSION_ID` disagrees with the
  active task owner, or when multiple active states are ambiguous.
- Set `TAV_OWNED_PATHS_MODE=warn` for advisory stderr warnings (exit 0).
- Set `TAV_OWNED_PATHS_STATE=<path>` or `TAV_SESSION_ID=<id>` to select a task
  state explicitly when multiple `.tav/state-*.json` files exist.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Sequence


WRITE_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
GLOB_CHARS = frozenset("*?[")


@dataclass(frozen=True)
class ActiveScope:
    state_file: Path
    state_rel: str
    task_id: str | None
    owner_session_id: str | None
    owned_write_paths: tuple[str, ...]


@dataclass(frozen=True)
class HookDecision:
    allowed: bool
    message: str | None = None


def normalize_rel_path(raw: str) -> str:
    text = raw.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    text = re.sub(r"/+", "/", text)
    if text != "/":
        text = text.rstrip("/")
    return text


def _case_norm(text: str) -> str:
    return text.lower() if os.name == "nt" else text


def _has_glob(pattern: str) -> bool:
    return any(ch in GLOB_CHARS for ch in pattern)


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    norm = normalize_rel_path(pattern)
    parts: list[str] = ["^"]
    idx = 0
    length = len(norm)
    while idx < length:
        if norm.startswith("**/", idx):
            parts.append("(?:.+/)?")
            idx += 3
        elif norm.startswith("**", idx):
            parts.append(".*")
            idx += 2
        elif norm[idx] == "*":
            parts.append("[^/]*")
            idx += 1
        elif norm[idx] == "?":
            parts.append("[^/]")
            idx += 1
        elif norm[idx] == "[":
            end = norm.find("]", idx + 1)
            if end == -1:
                parts.append(re.escape("["))
                idx += 1
            else:
                body = norm[idx + 1 : end]
                if body.startswith("!"):
                    body = "^" + body[1:]
                parts.append(f"[{body}]")
                idx = end + 1
        else:
            parts.append(re.escape(norm[idx]))
            idx += 1
    parts.append("$")
    flags = re.IGNORECASE if os.name == "nt" else 0
    return re.compile("".join(parts), flags)


def path_matches_pattern(rel_path: str, pattern: str) -> bool:
    norm_path = normalize_rel_path(rel_path)
    norm_pat = normalize_rel_path(pattern)
    if not norm_path or not norm_pat:
        return False
    if not _has_glob(norm_pat):
        cp = _case_norm(norm_path)
        ct = _case_norm(norm_pat)
        return cp == ct or cp.startswith(ct + "/")
    return _glob_to_regex(norm_pat).match(norm_path) is not None


def find_repo_root(start_dir: Path) -> Path:
    """Walk upward from `start_dir` to find the nearest `.tav` or `.git` root."""
    current = start_dir.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".tav").is_dir() or (candidate / ".git").exists():
            return candidate
    return current


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def load_scope_from_file(state_path: Path, repo_root: Path) -> ActiveScope | None:
    """Parse one `.tav/state*.json` file; return None if complete or no owned paths."""
    data = json.loads(state_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("state file root must be a JSON object")

    phase = (_optional_str(data.get("current_phase")) or "").lower()
    if phase == "complete":
        return None

    coord = data.get("coordination") if isinstance(data.get("coordination"), dict) else {}
    raw_owned = coord.get("owned_write_paths")
    if not isinstance(raw_owned, list):
        return None
    owned = tuple(
        norm
        for item in raw_owned
        if isinstance(item, str)
        for norm in (normalize_rel_path(item),)
        if norm
    )
    if not owned:
        return None

    resolved_state = state_path.resolve()
    try:
        state_rel = normalize_rel_path(str(resolved_state.relative_to(repo_root.resolve())))
    except ValueError:
        state_rel = normalize_rel_path(resolved_state.name)

    return ActiveScope(
        state_file=resolved_state,
        state_rel=state_rel,
        task_id=_optional_str(data.get("task_id")),
        owner_session_id=_optional_str(coord.get("owner_session_id")),
        owned_write_paths=owned,
    )


def discover_active_scopes(repo_root: Path) -> tuple[list[ActiveScope], list[str]]:
    tav_dir = repo_root / ".tav"
    if not tav_dir.is_dir():
        return [], []

    candidates: list[Path] = []
    default_state = tav_dir / "state.json"
    if default_state.is_file():
        candidates.append(default_state)
    candidates.extend(sorted(p for p in tav_dir.glob("state-*.json") if p.is_file()))

    scopes: list[ActiveScope] = []
    errors: list[str] = []
    for path in candidates:
        try:
            scope = load_scope_from_file(path, repo_root)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        if scope is not None:
            scopes.append(scope)
    return scopes, errors


def extract_target_paths(tool_name: str, tool_input: dict[str, Any]) -> list[str]:
    """Extract all target file paths from supported write-tool inputs."""
    paths: list[str] = []
    if tool_name == "NotebookEdit":
        raw = tool_input.get("notebook_path") or tool_input.get("file_path")
        if isinstance(raw, str) and raw.strip():
            paths.append(raw.strip())
        return paths

    for key in ("file_path", "path"):
        raw = tool_input.get(key)
        if isinstance(raw, str) and raw.strip():
            paths.append(raw.strip())

    edits = tool_input.get("edits")
    if isinstance(edits, list):
        for item in edits:
            if not isinstance(item, dict):
                continue
            raw = item.get("file_path") or item.get("path")
            if isinstance(raw, str) and raw.strip():
                paths.append(raw.strip())

    # Deduplicate while preserving order.
    deduped: list[str] = []
    seen: set[str] = set()
    for path in paths:
        key = _case_norm(path)
        if key not in seen:
            seen.add(key)
            deduped.append(path)
    return deduped


def resolve_target_relative(raw_target: str, base_cwd: Path, repo_root: Path) -> tuple[str | None, Path]:
    """Resolve `raw_target` relative to `repo_root`, or None if outside repo root."""
    candidate = Path(raw_target)
    resolved = candidate.resolve() if candidate.is_absolute() else (base_cwd / candidate).resolve()
    root_resolved = repo_root.resolve()
    try:
        rel = resolved.relative_to(root_resolved)
    except ValueError:
        return None, resolved
    return normalize_rel_path(str(rel)), resolved


def evaluate_hook(payload: dict[str, Any], env: dict[str, str]) -> HookDecision:
    if env.get("TAV_OWNED_PATHS_DISABLED", "").strip().lower() in {"1", "true", "yes"}:
        return HookDecision(allowed=True)

    tool_name = str(payload.get("tool_name") or "").strip()
    if tool_name not in WRITE_TOOLS:
        return HookDecision(allowed=True)

    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return HookDecision(allowed=True)

    targets = extract_target_paths(tool_name, tool_input)
    if not targets:
        return HookDecision(allowed=True)

    raw_cwd = payload.get("cwd")
    base_cwd = Path(raw_cwd).resolve() if isinstance(raw_cwd, str) and raw_cwd.strip() else Path.cwd().resolve()
    repo_root = find_repo_root(base_cwd)

    session_id = (
        env.get("TAV_SESSION_ID", "").strip()
        or _optional_str(payload.get("session_id"))
        or ""
    )
    explicit_state = env.get("TAV_OWNED_PATHS_STATE", "").strip()

    scope: ActiveScope | None = None
    if explicit_state:
        state_path = Path(explicit_state)
        if not state_path.is_absolute():
            state_path = (repo_root / state_path).resolve()
        if not state_path.is_file():
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] TAV_OWNED_PATHS_STATE points to missing file: {state_path}. "
                    "Fix the path or unset TAV_OWNED_PATHS_STATE."
                ),
            )
        try:
            scope = load_scope_from_file(state_path, repo_root)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return HookDecision(
                allowed=False,
                message=f"[tav-owned-paths] Failed to parse {state_path}: {exc}",
            )
        if scope is None:
            return HookDecision(allowed=True)
    else:
        scopes, parse_errors = discover_active_scopes(repo_root)
        if not scopes:
            if parse_errors:
                return HookDecision(
                    allowed=False,
                    message=(
                        "[tav-owned-paths] Could not parse active .tav state file(s): "
                        + "; ".join(parse_errors)
                    ),
                )
            return HookDecision(allowed=True)

        if len(scopes) == 1:
            scope = scopes[0]
            if (
                session_id
                and scope.owner_session_id
                and scope.owner_session_id != session_id
            ):
                return HookDecision(
                    allowed=False,
                    message=(
                        f"[tav-owned-paths] Active task '{scope.task_id or scope.state_rel}' is owned by "
                        f"'{scope.owner_session_id}', not current session '{session_id}'. "
                        "Complete an explicit handoff or reassign ownership before editing."
                    ),
                )
        else:
            if not session_id:
                names = ", ".join(s.state_rel for s in scopes)
                return HookDecision(
                    allowed=False,
                    message=(
                        f"[tav-owned-paths] Multiple active TAV states exist ({names}) without "
                        "TAV_SESSION_ID or TAV_OWNED_PATHS_STATE. Set one to select your owned scope."
                    ),
                )
            matched = [s for s in scopes if s.owner_session_id == session_id]
            if len(matched) != 1:
                names = ", ".join(f"{s.state_rel}({s.owner_session_id or 'unassigned'})" for s in scopes)
                return HookDecision(
                    allowed=False,
                    message=(
                        f"[tav-owned-paths] Session '{session_id}' matched {len(matched)} active TAV states "
                        f"({names}). Set TAV_OWNED_PATHS_STATE or resolve duplicate ownership."
                    ),
                )
            scope = matched[0]

    # Check every target path against the selected scope.
    violations: list[str] = []
    for raw_target in targets:
        rel_path, resolved_abs = resolve_target_relative(raw_target, base_cwd, repo_root)
        if rel_path is None:
            violations.append(f"{raw_target} (resolves outside repo root: {resolved_abs})")
            continue
        if _case_norm(rel_path) == _case_norm(scope.state_rel):
            continue
        if not any(path_matches_pattern(rel_path, pat) for pat in scope.owned_write_paths):
            violations.append(rel_path)

    if violations:
        owned_display = ", ".join(scope.owned_write_paths)
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked {tool_name} on unowned path(s): {', '.join(violations)}\n"
                f"  Active task: {scope.task_id or scope.state_rel} (owner: {scope.owner_session_id or 'unassigned'})\n"
                f"  Owned write paths: [{owned_display}]\n"
                "  Update the assignment/state or set TAV_OWNED_PATHS_MODE=warn for advisory mode."
            ),
        )
    return HookDecision(allowed=True)


def main(argv: Sequence[str] | None = None) -> int:
    del argv
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    raw_stdin = sys.stdin.read().strip()
    if not raw_stdin:
        return 0
    try:
        payload = json.loads(raw_stdin)
    except json.JSONDecodeError as exc:
        print(f"[tav-owned-paths] Invalid hook JSON payload: {exc}", file=sys.stderr)
        return 0

    if not isinstance(payload, dict):
        return 0

    decision = evaluate_hook(payload, dict(os.environ))
    if decision.allowed:
        return 0

    mode = os.environ.get("TAV_OWNED_PATHS_MODE", "enforce").strip().lower()
    if decision.message:
        prefix = "[WARN] " if mode == "warn" else ""
        print(f"{prefix}{decision.message}", file=sys.stderr)
    return 0 if mode == "warn" else 2


if __name__ == "__main__":
    sys.exit(main())
