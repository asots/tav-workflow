#!/usr/bin/env python3
"""Opt-in PreToolUse guardrail enforcing TAV `coordination.owned_write_paths`.

Reads a Claude Code PreToolUse JSON payload from stdin and checks file-editing
tool calls (`Edit`, `Write`, `MultiEdit`, `NotebookEdit`) against the active
`.tav/state*.json` ownership scope.

Opt-in behavior:
- Does nothing (exit 0) when disabled, when the tool is not a file-edit tool,
  or when the repository has no active `.tav/state*.json` with `owned_write_paths`.
- Exits 2 (blocking the tool call with a stderr diagnostic) when an edit targets
  a path outside `owned_write_paths`, targets a sibling `.tav/state*.json` file
  (even if `owned_write_paths` includes `.`), when `owned_write_paths` contains
  invalid/escaping/non-string entries, when `TAV_SESSION_ID` disagrees with the
  active task owner, when multiple active states are ambiguous, or when a
  non-empty stdin hook payload is malformed JSON (fail-closed in enforce mode).
- Set `TAV_OWNED_PATHS_MODE=warn` for advisory stderr warnings (exit 0).
- Set `TAV_OWNED_PATHS_STATE=<path>` or `TAV_SESSION_ID=<id>` to select a task
  state explicitly when multiple `.tav/state-*.json` files exist.
- Set `TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS=edit_file,write_file` (comma-separated)
  to extend file-write tool matching for non-Claude-Code hosts.
- Set `TAV_OWNED_PATHS_DENY_BASH=1` to block shell tools (`Bash`, `bash`, `Shell`,
  `shell`, `run_command`) while an active scope is enforced (shell tools pass
  through by default so verification commands can still run).
- Edits to the active `.tav/state*.json` file itself are allowed for normal
  phase/progress updates, but mutating `coordination.owned_write_paths`,
  `coordination.owner_session_id`, or `coordination.coordinator_session_id`
  is blocked unless `TAV_OWNED_PATHS_ALLOW_REASSIGN=1` is set, and transitioning
  `current_phase` to `complete` (which disables the guardrail) is blocked unless
  `TAV_OWNED_PATHS_ALLOW_COMPLETE=1` or `TAV_OWNED_PATHS_ALLOW_REASSIGN=1` is set.
- When `TAV_SESSION_ID` is unset in a single-active-state Claude Code session,
  an auto-injected UUID `payload.session_id` will not deadlock a human-readable
  `owner_session_id`; set `TAV_SESSION_ID` or `TAV_OWNED_PATHS_STRICT_SESSION=1`
  to enforce strict string matching on readable labels.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import posixpath
import re
import sys
from typing import Any, Sequence


WRITE_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
SHELL_TOOLS = frozenset({"Bash", "bash", "Shell", "shell", "run_command"})
PATH_KEYS = ("file_path", "filePath", "path", "Path", "target_file", "TargetFile", "filename")
NOTEBOOK_PATH_KEYS = ("notebook_path", "notebookPath", "file_path", "filePath", "path", "Path")
GLOB_CHARS = frozenset("*?[")
WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:")
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def _env_truthy(env: dict[str, str], key: str) -> bool:
    return env.get(key, "").strip().lower() in {"1", "true", "yes"}


def _parse_extra_write_tools(env: dict[str, str]) -> frozenset[str]:
    raw = env.get("TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS", "")
    if not raw.strip():
        return frozenset()
    return frozenset(item.strip() for item in raw.split(",") if item.strip())


def _is_drive_or_unc_path(raw: str) -> bool:
    stripped = raw.strip()
    return bool(WIN_DRIVE_RE.match(stripped)) or stripped.startswith("\\\\")


def _is_tav_state_file(rel_path: str) -> bool:
    norm = _case_norm(normalize_rel_path(rel_path))
    if not norm.startswith(".tav/"):
        return False
    name = norm[len(".tav/") :]
    if "/" in name:
        return False
    return name == "state.json" or (name.startswith("state-") and name.endswith(".json"))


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


def _is_case_insensitive_os() -> bool:
    return os.name == "nt" or sys.platform == "darwin"


def _strip_win_long_prefix(path_str: str) -> str:
    if os.name == "nt" and path_str.startswith("\\\\?\\"):
        stripped = path_str[4:]
        if stripped.upper().startswith("UNC\\"):
            return "\\\\" + stripped[4:]
        return stripped
    return path_str


def _resolve_clean(path: Path) -> Path:
    resolved = path.resolve()
    cleaned = _strip_win_long_prefix(str(resolved))
    return Path(cleaned)


def normalize_rel_path(raw: str) -> str:
    text = raw.strip().replace("\\", "/")
    if not text:
        return ""
    while text.startswith("/"):
        text = text[1:]
    if not text:
        return "."
    text = re.sub(r"/+", "/", text)
    if text != ".":
        text = text.rstrip("/")
    norm = posixpath.normpath(text)
    if norm == ".." or norm.startswith("../"):
        return ""
    return norm


def _case_norm(text: str) -> str:
    return text.lower() if _is_case_insensitive_os() else text


def _paths_equal(a: Path, b: Path) -> bool:
    return _case_norm(str(_resolve_clean(a))) == _case_norm(str(_resolve_clean(b)))


def _has_glob(pattern: str) -> bool:
    return any(ch in GLOB_CHARS for ch in pattern)


def _is_route_segment_bracket(norm: str, start: int, end: int) -> bool:
    """Detect literal route parameters like `[id]`, `[...slug]`, `[[...slug]]`."""
    if "*" in norm or "?" in norm:
        return False
    body = norm[start + 1 : end]
    if not body:
        return False
    if body.startswith("[") or ".." in body:
        return True
    at_seg_start = start == 0 or norm[start - 1] == "/"
    at_seg_end = end + 1 == len(norm) or norm[end + 1] == "/" or norm[end + 1] == "."
    if at_seg_start and at_seg_end and "-" not in body and not body.startswith(("!", "^")):
        return True
    return False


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
            if norm.startswith("[[", idx):
                end = norm.find("]]", idx + 2)
                if end != -1:
                    parts.append(re.escape(norm[idx : end + 2]))
                    idx = end + 2
                    continue
            end = norm.find("]", idx + 1)
            if end == -1:
                parts.append(re.escape("["))
                idx += 1
            elif _is_route_segment_bracket(norm, idx, end):
                parts.append(re.escape(norm[idx : end + 1]))
                idx = end + 1
            else:
                body = norm[idx + 1 : end]
                if not body or body in {"!", "^"}:
                    raise ValueError(f"Invalid empty character class in pattern: {pattern!r}")
                if body.startswith("!"):
                    body = "^" + body[1:]
                parts.append(f"[{body}]")
                idx = end + 1
        else:
            parts.append(re.escape(norm[idx]))
            idx += 1
    parts.append("$")
    flags = re.IGNORECASE if _is_case_insensitive_os() else 0
    try:
        return re.compile("".join(parts), flags)
    except re.error as exc:
        raise ValueError(f"Invalid glob pattern {pattern!r}: {exc}") from exc


def path_matches_pattern(rel_path: str, pattern: str) -> bool:
    norm_path = normalize_rel_path(rel_path)
    norm_pat = normalize_rel_path(pattern)
    if not norm_path or not norm_pat:
        return False
    if norm_pat == ".":
        return True
    cp = _case_norm(norm_path)
    ct = _case_norm(norm_pat)
    if not _has_glob(norm_pat):
        return cp == ct or cp.startswith(ct + "/")
    regex = _glob_to_regex(norm_pat)
    if cp == ct or cp.startswith(ct + "/"):
        return True
    return regex.match(norm_path) is not None


def find_repo_root(start_dir: Path) -> Path:
    """Walk upward from `start_dir` to find `.git` root first, falling back to `.tav`."""
    current = _resolve_clean(start_dir)
    tav_fallback: Path | None = None
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
        if tav_fallback is None and (candidate / ".tav").is_dir():
            tav_fallback = candidate
    return tav_fallback or current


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
    if raw_owned is None:
        return None
    if not isinstance(raw_owned, list):
        raise ValueError("coordination.owned_write_paths must be a list of repo-relative paths")
    if not raw_owned:
        return None
    owned_list: list[str] = []
    for item in raw_owned:
        if not isinstance(item, str) or not item.strip() or _is_drive_or_unc_path(item):
            raise ValueError(
                f"Invalid owned_write_paths entry {item!r}: must be a non-empty repo-relative path without '..' traversal"
            )
        norm = normalize_rel_path(item)
        if not norm:
            raise ValueError(
                f"Invalid owned_write_paths entry {item!r}: must be a non-empty repo-relative path without '..' traversal"
            )
        owned_list.append(norm)
    owned = tuple(owned_list)

    resolved_state = _resolve_clean(state_path)
    root_resolved = _resolve_clean(repo_root)
    try:
        state_rel = normalize_rel_path(str(resolved_state.relative_to(root_resolved)))
    except ValueError:
        state_rel = str(resolved_state)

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
        for key in NOTEBOOK_PATH_KEYS:
            raw = tool_input.get(key)
            if isinstance(raw, str) and raw.strip():
                paths.append(raw.strip())
                break
        return paths

    for key in PATH_KEYS:
        raw = tool_input.get(key)
        if isinstance(raw, str) and raw.strip():
            paths.append(raw.strip())

    edits = tool_input.get("edits")
    if isinstance(edits, list):
        for item in edits:
            if not isinstance(item, dict):
                continue
            for key in PATH_KEYS:
                raw = item.get(key)
                if isinstance(raw, str) and raw.strip():
                    paths.append(raw.strip())
                    break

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
    candidate = Path(_strip_win_long_prefix(raw_target))
    resolved = _resolve_clean(candidate if candidate.is_absolute() else (base_cwd / candidate))
    root_resolved = _resolve_clean(repo_root)
    try:
        rel = resolved.relative_to(root_resolved)
    except ValueError:
        return None, resolved
    return normalize_rel_path(str(rel)), resolved


PROTECTED_COORD_FIELDS = ("owned_write_paths", "owner_session_id", "coordinator_session_id")


def _extract_protected_coord(data: dict[str, Any]) -> dict[str, Any]:
    coord = data.get("coordination")
    if not isinstance(coord, dict):
        return {k: None for k in PROTECTED_COORD_FIELDS}
    out: dict[str, Any] = {}
    for key in PROTECTED_COORD_FIELDS:
        val = coord.get(key)
        if key == "owned_write_paths" and isinstance(val, list):
            out[key] = [
                normalize_rel_path(x)
                if isinstance(x, str) and not _is_drive_or_unc_path(x) and normalize_rel_path(x)
                else x
                for x in val
            ]
        else:
            out[key] = _optional_str(val)
    return out


def _apply_edit_text(text: str, old_str: str, new_str: str, replace_all: bool) -> str | None:
    if not old_str:
        return None
    if old_str not in text:
        return None
    if replace_all:
        return text.replace(old_str, new_str)
    if text.count(old_str) > 1:
        return None
    return text.replace(old_str, new_str, 1)


def check_state_file_mutation(
    tool_name: str,
    tool_input: dict[str, Any],
    scope: ActiveScope,
    base_cwd: Path,
    repo_root: Path,
    env: dict[str, str],
) -> HookDecision | None:
    """Prevent a worker from widening owned_write_paths, hijacking owner fields, or self-disabling via complete."""
    allow_reassign = env.get("TAV_OWNED_PATHS_ALLOW_REASSIGN", "").strip().lower() in {"1", "true", "yes"}
    if allow_reassign:
        return None
    allow_complete = env.get("TAV_OWNED_PATHS_ALLOW_COMPLETE", "").strip().lower() in {"1", "true", "yes"}

    try:
        current_text = scope.state_file.read_text(encoding="utf-8")
        current_data = json.loads(current_text)
    except (OSError, json.JSONDecodeError) as exc:
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked {tool_name} on unreadable active state {scope.state_rel}: {exc}",
        )
    if not isinstance(current_data, dict):
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked {tool_name}: active state {scope.state_rel} is not a JSON object.",
        )

    before = _extract_protected_coord(current_data)
    before_phase = (_optional_str(current_data.get("current_phase")) or "").lower()
    candidate_text: str | None = None

    if tool_name == "NotebookEdit":
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked NotebookEdit on active JSON state {scope.state_rel}. "
                "Use Edit or Write for verified state updates."
            ),
        )
    elif tool_name == "Write":
        content = tool_input.get("content")
        if not isinstance(content, str):
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] Blocked Write to active state {scope.state_rel} without string content."
                ),
            )
        candidate_text = content
    elif tool_name == "Edit":
        old_s = tool_input.get("old_string")
        new_s = tool_input.get("new_string")
        if not isinstance(old_s, str) or not isinstance(new_s, str):
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] Blocked Edit to active state {scope.state_rel} without valid old_string/new_string."
                ),
            )
        candidate_text = _apply_edit_text(
            current_text, old_s, new_s, bool(tool_input.get("replace_all"))
        )
        if candidate_text is None:
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] Blocked unverifiable Edit on active state {scope.state_rel}: "
                    "old_string did not uniquely match current state file content."
                ),
            )
    elif tool_name == "MultiEdit":
        edits = tool_input.get("edits")
        top_raw_path = tool_input.get("file_path") or tool_input.get("path")
        if not isinstance(edits, list):
            return HookDecision(
                allowed=False,
                message=f"[tav-owned-paths] Blocked MultiEdit on active state {scope.state_rel} with non-list edits.",
            )
        sim_text = current_text
        touched_state = False
        unmatched_state_edit = False
        for item in edits:
            if not isinstance(item, dict):
                continue
            raw_path = item.get("file_path") or item.get("path") or top_raw_path
            if not isinstance(raw_path, str) or not raw_path.strip():
                continue
            _, resolved_abs = resolve_target_relative(raw_path.strip(), base_cwd, repo_root)
            if not _paths_equal(resolved_abs, scope.state_file):
                continue
            touched_state = True
            old_s = item.get("old_string")
            new_s = item.get("new_string")
            if not isinstance(old_s, str) or not isinstance(new_s, str):
                return HookDecision(
                    allowed=False,
                    message=(
                        f"[tav-owned-paths] Blocked MultiEdit on active state {scope.state_rel} "
                        "without valid old_string/new_string."
                    ),
                )
            updated = _apply_edit_text(sim_text, old_s, new_s, bool(item.get("replace_all")))
            if updated is None:
                if any(k in old_s or k in new_s for k in (*PROTECTED_COORD_FIELDS, "current_phase")):
                    return HookDecision(
                        allowed=False,
                        message=(
                            f"[tav-owned-paths] Blocked MultiEdit touching protected fields in "
                            f"{scope.state_rel}. Set TAV_OWNED_PATHS_ALLOW_REASSIGN=1 for coordinator reassignment."
                        ),
                    )
                unmatched_state_edit = True
                continue
            sim_text = updated
        if not touched_state:
            return HookDecision(
                allowed=False,
                message=f"[tav-owned-paths] Blocked MultiEdit targeting active state {scope.state_rel} with no verifiable edits.",
            )
        candidate_text = sim_text
        # Validate protected fields on whatever matched before failing closed on any unmatched state edit.
        try:
            partial_after = json.loads(candidate_text)
        except json.JSONDecodeError as exc:
            return HookDecision(
                allowed=False,
                message=f"[tav-owned-paths] Blocked invalid JSON write to active state {scope.state_rel}: {exc}",
            )
        if isinstance(partial_after, dict):
            partial_changed = [
                key for key in PROTECTED_COORD_FIELDS if before.get(key) != _extract_protected_coord(partial_after).get(key)
            ]
            if partial_changed:
                return HookDecision(
                    allowed=False,
                    message=(
                        f"[tav-owned-paths] Blocked MultiEdit modifying protected coordination field(s) "
                        f"({', '.join(partial_changed)}) in {scope.state_rel}. Workers cannot self-widen owned_write_paths "
                        "or change session ownership; coordinator reassignment requires TAV_OWNED_PATHS_ALLOW_REASSIGN=1."
                    ),
                )
        if unmatched_state_edit:
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] Blocked unverifiable MultiEdit on active state {scope.state_rel}: "
                    "an edit entry did not match current state file content."
                ),
            )

    if candidate_text is None:
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked unverifiable {tool_name} on active state {scope.state_rel}.",
        )

    try:
        after_data = json.loads(candidate_text)
    except json.JSONDecodeError as exc:
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked invalid JSON write to active state {scope.state_rel}: {exc}",
        )
    if not isinstance(after_data, dict):
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked non-object JSON write to active state {scope.state_rel}.",
        )

    after = _extract_protected_coord(after_data)
    changed = [key for key in PROTECTED_COORD_FIELDS if before.get(key) != after.get(key)]
    if changed:
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked {tool_name} modifying protected coordination field(s) "
                f"({', '.join(changed)}) in {scope.state_rel}. Workers cannot self-widen owned_write_paths "
                "or change session ownership; coordinator reassignment requires TAV_OWNED_PATHS_ALLOW_REASSIGN=1."
            ),
        )

    after_phase = (_optional_str(after_data.get("current_phase")) or "").lower()
    if before_phase != "complete" and after_phase == "complete" and not allow_complete:
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked {tool_name} setting current_phase='complete' in {scope.state_rel}. "
                "Workers cannot self-disable the owned-paths guardrail; set TAV_OWNED_PATHS_ALLOW_COMPLETE=1 "
                "(or TAV_OWNED_PATHS_ALLOW_REASSIGN=1) when closing out a verified task."
            ),
        )
    return None


def _is_uuid(value: str) -> bool:
    return bool(UUID_RE.match(value))


def _session_id_conflicts(
    *,
    owner_session_id: str | None,
    explicit_session_id: str,
    payload_session_id: str,
    strict_session: bool,
) -> tuple[bool, str]:
    """Return (conflicts, effective_session_id) for single-scope ownership validation."""
    if not owner_session_id:
        return False, explicit_session_id or payload_session_id
    if explicit_session_id:
        return owner_session_id != explicit_session_id, explicit_session_id
    if not payload_session_id or owner_session_id == payload_session_id:
        return False, payload_session_id
    if strict_session:
        return True, payload_session_id
    # In Claude Code, `payload.session_id` is an auto-injected runtime UUID that
    # models cannot observe when writing a human-readable `owner_session_id`.
    # Enforce mismatch when both are UUIDs or when payload is non-UUID, without
    # deadlocking single-session users on a readable label.
    if _is_uuid(payload_session_id) and not _is_uuid(owner_session_id):
        return False, payload_session_id
    return True, payload_session_id


def evaluate_hook(payload: dict[str, Any], env: dict[str, str]) -> HookDecision:
    if _env_truthy(env, "TAV_OWNED_PATHS_DISABLED"):
        return HookDecision(allowed=True)

    tool_name = str(payload.get("tool_name") or "").strip()
    write_tools = WRITE_TOOLS | _parse_extra_write_tools(env)
    deny_bash = _env_truthy(env, "TAV_OWNED_PATHS_DENY_BASH")
    is_shell_tool = deny_bash and (tool_name in SHELL_TOOLS)
    if tool_name not in write_tools and not is_shell_tool:
        return HookDecision(allowed=True)

    raw_cwd = payload.get("cwd")
    base_cwd = _resolve_clean(Path(raw_cwd)) if isinstance(raw_cwd, str) and raw_cwd.strip() else _resolve_clean(Path.cwd())
    repo_root = find_repo_root(base_cwd)

    explicit_session_id = env.get("TAV_SESSION_ID", "").strip()
    payload_session_id = _optional_str(payload.get("session_id")) or ""
    session_id = explicit_session_id or payload_session_id
    strict_session = _env_truthy(env, "TAV_OWNED_PATHS_STRICT_SESSION")
    allow_reassign = _env_truthy(env, "TAV_OWNED_PATHS_ALLOW_REASSIGN")
    explicit_state = env.get("TAV_OWNED_PATHS_STATE", "").strip()

    scope: ActiveScope | None = None
    if explicit_state:
        state_path = Path(_strip_win_long_prefix(explicit_state))
        if not state_path.is_absolute():
            state_path = _resolve_clean(repo_root / state_path)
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
        if parse_errors:
            return HookDecision(
                allowed=False,
                message=(
                    "[tav-owned-paths] Could not parse active .tav state file(s): "
                    + "; ".join(parse_errors)
                ),
            )
        if not scopes:
            return HookDecision(allowed=True)

        if len(scopes) == 1:
            scope = scopes[0]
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

    if is_shell_tool:
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked shell tool '{tool_name}' while active scope "
                f"'{scope.task_id or scope.state_rel}' is enforced (TAV_OWNED_PATHS_DENY_BASH=1). "
                "Shell commands can bypass file-path guardrails; unset TAV_OWNED_PATHS_DENY_BASH "
                "when running authorized verification commands."
            ),
        )

    # Fail closed on malformed write-tool payloads once an active scope is enforced.
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return HookDecision(
            allowed=False,
            message=f"[tav-owned-paths] Blocked {tool_name}: tool_input must be a JSON object while active scope is enforced.",
        )

    targets = extract_target_paths(tool_name, tool_input)
    if not targets:
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Blocked {tool_name}: could not extract target path from tool_input "
                "while active scope is enforced."
            ),
        )

    # Enforce owner_session_id consistently without deadlocking Claude Code UUIDs on readable single-session labels.
    conflicts, effective_sid = _session_id_conflicts(
        owner_session_id=scope.owner_session_id,
        explicit_session_id=explicit_session_id,
        payload_session_id=payload_session_id,
        strict_session=strict_session,
    )
    if conflicts:
        return HookDecision(
            allowed=False,
            message=(
                f"[tav-owned-paths] Active task '{scope.task_id or scope.state_rel}' is owned by "
                f"'{scope.owner_session_id}', not current session '{effective_sid}'. "
                "Complete an explicit handoff or reassign ownership before editing."
            ),
        )

    # Check every target path against the selected scope.
    violations: list[str] = []
    for raw_target in targets:
        rel_path, resolved_abs = resolve_target_relative(raw_target, base_cwd, repo_root)
        if _paths_equal(resolved_abs, scope.state_file):
            state_guard = check_state_file_mutation(
                tool_name, tool_input, scope, base_cwd, repo_root, env
            )
            if state_guard is not None:
                return state_guard
            continue
        if rel_path is None:
            violations.append(f"{raw_target} (resolves outside repo root: {resolved_abs})")
            continue
        if _is_tav_state_file(rel_path) and not allow_reassign:
            return HookDecision(
                allowed=False,
                message=(
                    f"[tav-owned-paths] Blocked {tool_name} on sibling TAV state file '{rel_path}' "
                    f"(active scope belongs to '{scope.state_rel}'). "
                    "Set TAV_OWNED_PATHS_ALLOW_REASSIGN=1 for coordinator state management."
                ),
            )
        try:
            matched = any(path_matches_pattern(rel_path, pat) for pat in scope.owned_write_paths)
        except ValueError as exc:
            return HookDecision(
                allowed=False,
                message=f"[tav-owned-paths] Invalid owned_write_paths configuration in {scope.state_rel}: {exc}",
            )
        if not matched:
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

    if os.environ.get("TAV_OWNED_PATHS_DISABLED", "").strip().lower() in {"1", "true", "yes"}:
        return 0

    mode = os.environ.get("TAV_OWNED_PATHS_MODE", "enforce").strip().lower()
    raw_stdin = sys.stdin.read().strip()
    if not raw_stdin:
        return 0
    try:
        payload = json.loads(raw_stdin)
    except json.JSONDecodeError as exc:
        prefix = "[WARN] " if mode == "warn" else ""
        print(f"{prefix}[tav-owned-paths] Invalid hook JSON payload: {exc}", file=sys.stderr)
        return 0 if mode == "warn" else 2

    if not isinstance(payload, dict):
        prefix = "[WARN] " if mode == "warn" else ""
        print(f"{prefix}[tav-owned-paths] Invalid hook JSON payload: root must be a JSON object", file=sys.stderr)
        return 0 if mode == "warn" else 2

    decision = evaluate_hook(payload, dict(os.environ))
    if decision.allowed:
        return 0

    if decision.message:
        prefix = "[WARN] " if mode == "warn" else ""
        print(f"{prefix}{decision.message}", file=sys.stderr)
    return 0 if mode == "warn" else 2


if __name__ == "__main__":
    sys.exit(main())
