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
                "version": "3.24.0",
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


def assert_rc(name: str, res: subprocess.CompletedProcess[str], expected_rc: int, needle: str = "") -> None:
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

        # Owned directory file, exact file, zero-segment ** glob, and active state file itself.
        for label, target in (
            ("owned dir child", str(repo / "src" / "auth" / "login.ts")),
            ("owned exact file", "README.md"),
            ("owned ** zero-segment", "docs/guide.md"),
            ("owned ** nested", "docs/sub/guide.md"),
            ("own state file", ".tav/state.json"),
        ):
            res = invoke_hook(
                {"tool_name": "Write", "cwd": str(repo), "tool_input": {"file_path": target}},
                cwd=repo,
            )
            assert_rc(label, res, 0)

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

        # 4. Completed states do not block edits.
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

    print("check-owned-paths-hook tests passed (16 assertions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
