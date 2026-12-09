#!/usr/bin/env python3
"""Self-contained tests for scripts/check-owned-paths-hook.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts" / "check-owned-paths-hook.py"


def invoke_hook(
    payload: dict,
    *,
    cwd: Path,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = {
        key: val
        for key, val in os.environ.items()
        if not key.startswith("TAV_OWNED_PATHS_") and key != "TAV_SESSION_ID"
    }
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        text=True,
        encoding="utf-8",
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
    )


def write_state(
    repo: Path,
    filename: str,
    *,
    task_id: str,
    phase: str,
    owner: str,
    owned_paths: list[str],
) -> Path:
    tav_dir = repo / ".tav"
    tav_dir.mkdir(parents=True, exist_ok=True)
    state_path = tav_dir / filename
    state_path.write_text(
        json.dumps(
            {
                "version": "3.25.0",
                "task_id": task_id,
                "current_phase": phase,
                "coordination": {
                    "owner_session_id": owner,
                    "coordinator_session_id": "coord-1",
                    "workspace_path": str(repo),
                    "branch": "main",
                    "owned_write_paths": owned_paths,
                    "last_handoff": None,
                    "next_action": "implement",
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return state_path


ASSERTION_COUNT = 0


def assert_rc(name: str, res: subprocess.CompletedProcess[str], expected_rc: int, needle: str = "") -> None:
    global ASSERTION_COUNT
    ASSERTION_COUNT += 1
    if res.returncode != expected_rc:
        raise AssertionError(
            f"{name}: expected rc={expected_rc}, got {res.returncode}\n"
            f"stdout={res.stdout!r}\nstderr={res.stderr!r}"
        )
    if needle and needle not in res.stderr:
        raise AssertionError(f"{name}: expected {needle!r} in stderr, got {res.stderr!r}")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="tav-hook-test-") as tmp:
        base = Path(tmp)
        repo = base / "project"
        (repo / ".git").mkdir(parents=True)
        (repo / "src" / "auth").mkdir(parents=True)
        (repo / "src" / "billing").mkdir(parents=True)

        # 1. No .tav state -> pass-through.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
        )
        assert_rc("no-state pass-through", res, 0)

        # 2. Single active state with exact, dir prefix, and ** glob.
        write_state(
            repo,
            "state.json",
            task_id="tav-1",
            phase="actor",
            owner="session-a",
            owned_paths=["src/auth", "docs/**/*.md", "README.md"],
        )

        # Read-only tool always passes through.
        res = invoke_hook(
            {"tool_name": "Read", "cwd": str(repo), "tool_input": {"file_path": "src/billing/x.ts"}},
            cwd=repo,
        )
        assert_rc("read-only tool pass-through", res, 0)

        # Owned directory file, exact file, and zero-segment/nested ** globs.
        for label, target in (
            ("owned dir child", str(repo / "src" / "auth" / "login.ts")),
            ("owned exact file", "README.md"),
            ("owned ** zero-segment", "docs/guide.md"),
            ("owned ** nested", "docs/sub/guide.md"),
        ):
            res = invoke_hook(
                {"tool_name": "Write", "cwd": str(repo), "tool_input": {"file_path": target}},
                cwd=repo,
            )
            assert_rc(label, res, 0)

        # Updating normal fields in active state file itself is allowed when content is provided.
        single_state_obj = json.loads((repo / ".tav" / "state.json").read_text(encoding="utf-8"))
        single_state_next = json.loads(json.dumps(single_state_obj))
        single_state_next["current_phase"] = "verifier"
        res = invoke_hook(
            {
                "tool_name": "Write",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "content": json.dumps(single_state_next, indent=2),
                },
            },
            cwd=repo,
        )
        assert_rc("own state file verified write", res, 0)

        # Fail-closed checks on state file & malformed tool_input while scope is active.
        res = invoke_hook(
            {"tool_name": "Write", "cwd": str(repo), "tool_input": {"file_path": ".tav/state.json"}},
            cwd=repo,
        )
        assert_rc("state write without content blocked", res, 2, "without string content")

        res = invoke_hook(
            {
                "tool_name": "NotebookEdit",
                "cwd": str(repo),
                "tool_input": {"notebook_path": ".tav/state.json"},
            },
            cwd=repo,
        )
        assert_rc("state notebookedit blocked", res, 2, "Blocked NotebookEdit")

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "old_string": "definitely-not-in-state",
                    "new_string": "replacement",
                },
            },
            cwd=repo,
        )
        assert_rc("state unmatched edit blocked", res, 2, "unverifiable Edit")

        res = invoke_hook(
            {"tool_name": "Write", "cwd": str(repo), "tool_input": "not-a-dict"},
            cwd=repo,
        )
        assert_rc("non-dict tool_input blocked", res, 2, "must be a JSON object")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"old_string": "a", "new_string": "b"}},
            cwd=repo,
        )
        assert_rc("missing target path blocked", res, 2, "could not extract target path")

        # Claude Code auto-injected UUID payload.session_id must not deadlock a readable owner_session_id
        # in single-state mode when TAV_SESSION_ID is unset.
        claude_uuid = "11111111-2222-3333-4444-555555555555"
        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "session_id": claude_uuid,
                "tool_input": {"file_path": "src/auth/login.ts"},
            },
            cwd=repo,
        )
        assert_rc("claude uuid payload with readable owner allowed on owned path", res, 0)

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "session_id": claude_uuid,
                "tool_input": {"file_path": "src/billing/invoice.ts"},
            },
            cwd=repo,
        )
        assert_rc("claude uuid payload still blocks unowned path", res, 2, "src/billing/invoice.ts")

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "session_id": claude_uuid,
                "tool_input": {"file_path": "src/auth/login.ts"},
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STRICT_SESSION": "1"},
        )
        assert_rc("strict session mode blocks uuid vs readable owner", res, 2, "not current session")

        # Distinct UUID owner vs UUID payload MUST still block.
        write_state(
            repo,
            "state.json",
            task_id="tav-1",
            phase="actor",
            owner="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            owned_paths=["src/auth", "docs/**/*.md", "README.md"],
        )
        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "session_id": claude_uuid,
                "tool_input": {"file_path": "src/auth/login.ts"},
            },
            cwd=repo,
        )
        assert_rc("distinct uuid owner vs payload blocked", res, 2, "not current session")

        # Restore readable owner for subsequent single-state checks.
        write_state(
            repo,
            "state.json",
            task_id="tav-1",
            phase="actor",
            owner="session-a",
            owned_paths=["src/auth", "docs/**/*.md", "README.md"],
        )

        # Self-disabling guardrail via current_phase -> "complete" is blocked unless explicitly allowed.
        single_state_complete = json.loads(json.dumps(single_state_obj))
        single_state_complete["current_phase"] = "complete"
        res = invoke_hook(
            {
                "tool_name": "Write",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "content": json.dumps(single_state_complete, indent=2),
                },
            },
            cwd=repo,
        )
        assert_rc("self-disable via Write complete blocked", res, 2, "current_phase='complete'")

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "old_string": '"current_phase": "actor"',
                    "new_string": '"current_phase": "complete"',
                },
            },
            cwd=repo,
        )
        assert_rc("self-disable via Edit complete blocked", res, 2, "current_phase='complete'")

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "old_string": '"current_phase": "actor"',
                    "new_string": '"current_phase": "complete"',
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_ALLOW_COMPLETE": "1"},
        )
        assert_rc("complete transition allowed with ALLOW_COMPLETE=1", res, 0)

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state.json",
                    "old_string": '"current_phase": "actor"',
                    "new_string": '"current_phase": "complete"',
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_ALLOW_REASSIGN": "1"},
        )
        assert_rc("complete transition allowed with ALLOW_REASSIGN=1", res, 0)

        # Unowned file inside repo -> blocked (rc=2).
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
        )
        assert_rc("unowned file blocked", res, 2, "src/billing/invoice.ts")

        # Prefix trap: src/auth-extra.ts must NOT match owned `src/auth`.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth-extra.ts"}},
            cwd=repo,
        )
        assert_rc("prefix trap blocked", res, 2, "src/auth-extra.ts")

        # Path traversal outside repo root -> blocked.
        res = invoke_hook(
            {"tool_name": "Write", "cwd": str(repo), "tool_input": {"file_path": str(base / "outside.txt")}},
            cwd=repo,
        )
        assert_rc("outside repo blocked", res, 2, "outside repo root")

        # MultiEdit with one owned + one unowned -> blocked.
        res = invoke_hook(
            {
                "tool_name": "MultiEdit",
                "cwd": str(repo),
                "tool_input": {
                    "edits": [
                        {"file_path": "src/auth/login.ts"},
                        {"file_path": "src/billing/invoice.ts"},
                    ]
                },
            },
            cwd=repo,
        )
        assert_rc("multiedit partial unowned blocked", res, 2, "src/billing/invoice.ts")

        # Warn mode -> rc=0 with warning on stderr.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_MODE": "warn"},
        )
        assert_rc("warn mode advisory", res, 0, "[WARN]")

        # Mismatched TAV_SESSION_ID against single active state -> blocked.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-other"},
        )
        assert_rc("wrong session blocked", res, 2, "not current session")

        # 3. Multiple active states: require TAV_SESSION_ID or TAV_OWNED_PATHS_STATE.
        (repo / ".tav" / "state.json").unlink()
        state_a = write_state(
            repo,
            "state-a.json",
            task_id="tav-a",
            phase="actor",
            owner="session-a",
            owned_paths=["src/auth/"],
        )
        write_state(
            repo,
            "state-b.json",
            task_id="tav-b",
            phase="actor",
            owner="session-b",
            owned_paths=["src/billing/"],
        )

        # Ambiguous without session ID -> blocked.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
        )
        assert_rc("multi-state ambiguous blocked", res, 2, "Multiple active TAV states")

        # Selected by TAV_SESSION_ID -> session-a allowed on auth, blocked on billing.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("multi-state session-a allowed", res, 0)

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("multi-state session-a blocked on b", res, 2, "src/billing/invoice.ts")

        # Explicit TAV_OWNED_PATHS_STATE overrides discovery.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a)},
        )
        assert_rc("explicit state env allowed", res, 0)

        # Explicit TAV_OWNED_PATHS_STATE still enforces owner_session_id when TAV_SESSION_ID is set.
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-b"},
        )
        assert_rc("explicit state wrong session blocked", res, 2, "not current session")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("explicit state matching session allowed", res, 0)

        # Updating normal fields in own state file is allowed; widening owned_write_paths or owner is blocked.
        state_a_obj = json.loads(state_a.read_text(encoding="utf-8"))
        state_a_phase_update = json.loads(json.dumps(state_a_obj))
        state_a_phase_update["current_phase"] = "verifier"
        res = invoke_hook(
            {
                "tool_name": "Write",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "content": json.dumps(state_a_phase_update, indent=2),
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("state phase update allowed", res, 0)

        state_a_widened = json.loads(json.dumps(state_a_obj))
        state_a_widened["coordination"]["owned_write_paths"].append("src/billing/")
        res = invoke_hook(
            {
                "tool_name": "Write",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "content": json.dumps(state_a_widened, indent=2),
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("state self-widening blocked", res, 2, "owned_write_paths")

        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "old_string": '"owner_session_id": "session-a"',
                    "new_string": '"owner_session_id": "session-other"',
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("state owner hijack blocked", res, 2, "owner_session_id")

        # Standard Claude Code MultiEdit (top-level file_path, edits without per-item file_path)
        res = invoke_hook(
            {
                "tool_name": "MultiEdit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "edits": [
                        {"old_string": '"src/auth/"', "new_string": '"src/auth/", "src/billing/"'},
                        {"old_string": '"coord-1"', "new_string": '"session-a"'},
                    ],
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("multiedit top-level file_path state widening blocked", res, 2, "owned_write_paths")

        res = invoke_hook(
            {
                "tool_name": "MultiEdit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "edits": [
                        {"old_string": '"nonexistent"', "new_string": '"still-nonexistent"'},
                        {"old_string": '"coord-1"', "new_string": '"session-a"'},
                    ],
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("multiedit unmatched-first + protected-second blocked", res, 2, "coordinator_session_id")

        res = invoke_hook(
            {
                "tool_name": "MultiEdit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "edits": [
                        {"old_string": '"current_phase": "actor"', "new_string": '"current_phase": "verifier"'},
                    ],
                },
            },
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_a), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("multiedit normal phase update allowed", res, 0)

        # Malformed JSON stdin fails closed in enforce mode and warns in warn mode.
        raw_env = {
            key: val
            for key, val in os.environ.items()
            if not key.startswith("TAV_OWNED_PATHS_") and key != "TAV_SESSION_ID"
        }
        bad_json_enforce = subprocess.run(
            [sys.executable, str(HOOK)],
            input="{invalid json",
            text=True,
            encoding="utf-8",
            cwd=repo,
            env=raw_env,
            capture_output=True,
            check=False,
        )
        assert_rc("malformed JSON fails closed in enforce mode", bad_json_enforce, 2, "Invalid hook JSON payload")

        bad_json_warn = subprocess.run(
            [sys.executable, str(HOOK)],
            input="{invalid json",
            text=True,
            encoding="utf-8",
            cwd=repo,
            env={**raw_env, "TAV_OWNED_PATHS_MODE": "warn"},
            capture_output=True,
            check=False,
        )
        assert_rc("malformed JSON warns in warn mode", bad_json_warn, 0, "[WARN]")

        res = invoke_hook(
            {
                "tool_name": "Write",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": str(state_a),
                    "content": json.dumps(state_a_widened, indent=2),
                },
            },
            cwd=repo,
            extra_env={
                "TAV_OWNED_PATHS_STATE": str(state_a),
                "TAV_SESSION_ID": "session-a",
                "TAV_OWNED_PATHS_ALLOW_REASSIGN": "1",
            },
        )
        assert_rc("coordinator reassign override allowed", res, 0)

        # 4. Bracket route segments, valid character classes, invalid globs, and pattern normalization.
        write_state(
            repo,
            "state-a.json",
            task_id="tav-routes",
            phase="actor",
            owner="session-a",
            owned_paths=[
                "app/users/[id]/page.tsx",
                "app/[[...slug]]/page.tsx",
                "src/v[0-9].ts",
                "/config/app.json",
            ],
        )
        (repo / ".tav" / "state-b.json").unlink()

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "app/users/[id]/page.tsx"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("nextjs bracket route exact allowed", res, 0)

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "app/users/i/page.tsx"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("nextjs bracket route does not match char class i", res, 2, "app/users/i/page.tsx")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "app/[[...slug]]/page.tsx"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("nextjs optional catch-all route allowed", res, 0)

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "app/s/page.tsx"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("nextjs optional catch-all does not match single char", res, 2, "app/s/page.tsx")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/v3.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("valid char-range glob matches digit", res, 0)

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/vx.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("valid char-range glob blocks non-digit", res, 2, "src/vx.ts")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "config/app.json"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("leading-slash pattern normalized", res, 0)

        # Invalid glob character class fails closed with rc=2 (no uncaught traceback).
        write_state(
            repo,
            "state-a.json",
            task_id="tav-bad-glob",
            phase="actor",
            owner="session-a",
            owned_paths=["app/[z-a]/page.tsx"],
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "app/x/page.tsx"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("invalid reversed glob range fails closed", res, 2, "Invalid owned_write_paths")

        # Pattern "." grants repo-wide write ownership.
        write_state(
            repo,
            "state-a.json",
            task_id="tav-dot",
            phase="actor",
            owner="session-a",
            owned_paths=["."],
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("dot pattern allows repo files", res, 0)

        # External TAV_OWNED_PATHS_STATE named README.md must NOT grant write access to repo README.md.
        ext_state = base / "README.md"
        ext_state.write_text(
            json.dumps(
                {
                    "version": "3.25.0",
                    "task_id": "tav-ext",
                    "current_phase": "actor",
                    "coordination": {
                        "owner_session_id": "session-a",
                        "owned_write_paths": ["src/auth/"],
                    },
                }
            ),
            encoding="utf-8",
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "README.md"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(ext_state), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("external state basename collision blocked", res, 2, "README.md")

        # 5. Sibling state protection even with ".", extra write tools, optional Bash guardrail,
        #    and fail-closed validation on invalid/escaping owned_write_paths.
        write_state(
            repo,
            "state-a.json",
            task_id="tav-dot-a",
            phase="actor",
            owner="session-a",
            owned_paths=["."],
        )
        state_b = write_state(
            repo,
            "state-b.json",
            task_id="tav-b",
            phase="actor",
            owner="session-b",
            owned_paths=["src/billing/"],
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": ".tav/state-b.json"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("sibling state blocked even with dot pattern", res, 2, "sibling TAV state file")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": ".tav/state-b.json"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a", "TAV_OWNED_PATHS_ALLOW_REASSIGN": "1"},
        )
        assert_rc("sibling state allowed with ALLOW_REASSIGN=1", res, 0)

        state_b.unlink()
        write_state(
            repo,
            "state-a.json",
            task_id="tav-a",
            phase="actor",
            owner="session-a",
            owned_paths=["src/auth/"],
        )

        # Bash passes through by default, blocked when TAV_OWNED_PATHS_DENY_BASH=1.
        res = invoke_hook(
            {"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "pytest"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("bash pass-through by default", res, 0)

        res = invoke_hook(
            {"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "sed -i 's/a/b/' src/billing/x.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a", "TAV_OWNED_PATHS_DENY_BASH": "1"},
        )
        assert_rc("bash blocked with DENY_BASH=1 under active scope", res, 2, "TAV_OWNED_PATHS_DENY_BASH=1")

        # Multi-host extra write tool names via TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS and `Path` key.
        res = invoke_hook(
            {"tool_name": "edit_file", "cwd": str(repo), "tool_input": {"Path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a", "TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS": "edit_file, write_file"},
        )
        assert_rc("extra write tool allowed on owned path", res, 0)

        res = invoke_hook(
            {"tool_name": "edit_file", "cwd": str(repo), "tool_input": {"Path": "src/billing/invoice.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a", "TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS": "edit_file, write_file"},
        )
        assert_rc("extra write tool blocked on unowned path", res, 2, "src/billing/invoice.ts")

        res = invoke_hook(
            {"tool_name": "edit_file", "cwd": str(repo), "tool_input": {"Path": ".tav/state-a.json"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a", "TAV_OWNED_PATHS_EXTRA_WRITE_TOOLS": "edit_file"},
        )
        assert_rc("extra write tool fails closed on active state file", res, 2, "unverifiable edit_file")

        # Ambiguous multi-match Edit (replace_all=False) on active state fails closed.
        res = invoke_hook(
            {
                "tool_name": "Edit",
                "cwd": str(repo),
                "tool_input": {
                    "file_path": ".tav/state-a.json",
                    "old_string": "\n",
                    "new_string": "\n",
                    "replace_all": False,
                },
            },
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("ambiguous multi-match edit on active state fails closed", res, 2, "uniquely match")

        # Invalid/escaping owned_write_paths entries fail closed instead of silently disabling the hook.
        for label, bad_owned in (
            ("escaping owned_write_paths fails closed", ["../outside"]),
            ("mixed valid and escaping owned_write_paths fails closed", ["src/auth/", "../outside"]),
            ("windows drive owned_write_paths fails closed", ["C:/outside/secret.txt"]),
        ):
            write_state(
                repo,
                "state-a.json",
                task_id="tav-bad-owned",
                phase="actor",
                owner="session-a",
                owned_paths=bad_owned,
            )
            res = invoke_hook(
                {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
                cwd=repo,
                extra_env={"TAV_SESSION_ID": "session-a"},
            )
            assert_rc(label, res, 2, "Invalid owned_write_paths entry")

        # Non-list owned_write_paths fails closed.
        bad_type_state = repo / ".tav" / "state-a.json"
        bad_type_state.write_text(
            json.dumps(
                {
                    "version": "3.25.0",
                    "task_id": "tav-bad-type",
                    "current_phase": "actor",
                    "coordination": {
                        "owner_session_id": "session-a",
                        "owned_write_paths": "src/auth/",
                    },
                }
            ),
            encoding="utf-8",
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("non-list owned_write_paths fails closed", res, 2, "must be a list")

        # Corrupted sibling state alongside valid state fails closed in auto-discovery,
        # while explicit TAV_OWNED_PATHS_STATE can still target the healthy state.
        state_healthy = write_state(
            repo,
            "state-a.json",
            task_id="tav-a",
            phase="actor",
            owner="session-a",
            owned_paths=["src/auth/"],
        )
        (repo / ".tav" / "state-broken.json").write_text("{broken json", encoding="utf-8")
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("corrupted sibling state fails closed in auto-discovery", res, 2, "state-broken.json")

        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/auth/login.ts"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_STATE": str(state_healthy), "TAV_SESSION_ID": "session-a"},
        )
        assert_rc("explicit healthy state bypasses broken sibling", res, 0)
        (repo / ".tav" / "state-broken.json").unlink()

        # Empty owned_write_paths [] legitimately disables guardrail (pass-through).
        write_state(
            repo,
            "state-a.json",
            task_id="tav-empty-owned",
            phase="actor",
            owner="session-a",
            owned_paths=[],
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
            extra_env={"TAV_SESSION_ID": "session-a"},
        )
        assert_rc("empty owned_write_paths passes through", res, 0)

        # 6. Completed states do not block edits or Bash even with DENY_BASH=1.
        write_state(
            repo,
            "state-a.json",
            task_id="tav-a",
            phase="complete",
            owner="session-a",
            owned_paths=["src/auth/"],
        )
        write_state(
            repo,
            "state-b.json",
            task_id="tav-b",
            phase="complete",
            owner="session-b",
            owned_paths=["src/billing/"],
        )
        res = invoke_hook(
            {"tool_name": "Edit", "cwd": str(repo), "tool_input": {"file_path": "src/billing/invoice.ts"}},
            cwd=repo,
        )
        assert_rc("completed states pass-through", res, 0)

        res = invoke_hook(
            {"tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git status"}},
            cwd=repo,
            extra_env={"TAV_OWNED_PATHS_DENY_BASH": "1"},
        )
        assert_rc("bash allowed with DENY_BASH=1 when no active scope", res, 0)

    print(f"check-owned-paths-hook tests passed ({ASSERTION_COUNT} assertions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
