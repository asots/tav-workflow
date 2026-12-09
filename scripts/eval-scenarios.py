#!/usr/bin/env python3
"""
Executable regression scenario harness for tav-workflow/tests/scenarios.md.

Modes:
  check   (default, offline) Deterministically validates scenario table schema,
          sequential IDs 1..N, Smoke Set references, parser invariants, blind
          prompt isolation, and that every cited rule file and heading resolves
          with non-empty content. (Structural/citation check only — does not
          execute an LLM behavioral benchmark.)
  export  (offline) Emits JSONL evaluation cases with extracted rule excerpts
          for external LLM eval runners (Promptfoo, Inspect, custom harnesses
          that can grant on-demand reference-reading tools).
  run     (online, optional) Runs an OpenAI-compatible chat-completions model
          and judge against the smoke set or selected scenario IDs using an API
          key supplied via environment variable (never hardcoded). Defaults to
          --blind (candidate sees only SKILL.md + a neutral reference index,
          without pre-injecting the target rule excerpt; note that scenarios
          citing references/ test SKILL.md routing/recall unless the runner
          provides file-reading tools); pass --no-blind for open-book
          rule-excerpt injection.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS_FILE = ROOT / "tests" / "scenarios.md"
SKILL_DIR = ROOT / "skills" / "tav-workflow"

RULE_RE = re.compile(r'`([^`]+)`\s*§\s*"([^"]+)"')
SMOKE_LINE_RE = re.compile(r"^-\s+(\d+)(?:\s*[–\-]\s*(\d+))?\s+[—–-]\s+(.+)$")


FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")


def _step_fence(
    line: str, fence_char: str | None, fence_len: int
) -> tuple[bool, str | None, int]:
    """Update Markdown fenced-code-block state for one line.

    Returns (inside_or_fence_line, new_fence_char, new_fence_len).
    """
    if fence_char is None:
        m = FENCE_OPEN_RE.match(line)
        if m:
            marker, info = m.group(1), m.group(2)
            # CommonMark: info strings for backtick fences cannot contain backticks.
            if marker[0] == "`" and "`" in info:
                return False, None, 0
            return True, marker[0], len(marker)
        return False, None, 0

    close_re = re.compile(rf"^\s{{0,3}}{re.escape(fence_char)}{{{fence_len},}}\s*$")
    if close_re.match(line):
        return True, None, 0
    return True, fence_char, fence_len


def _split_markdown_row(line: str) -> list[str]:
    """Split a Markdown table row into cells without breaking pipes in code spans."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]

    cells: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(s)
    code_tick_len = 0

    while i < n:
        ch = s[i]
        if ch == "`":
            j = i
            while j < n and s[j] == "`":
                j += 1
            run = j - i
            if code_tick_len == 0:
                code_tick_len = run
            elif run == code_tick_len:
                code_tick_len = 0
            buf.append(s[i:j])
            i = j
            continue
        if code_tick_len == 0 and ch == "\\" and i + 1 < n and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if code_tick_len == 0 and ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1

    cells.append("".join(buf).strip())
    return cells


def _extract_json_object(raw_text: str) -> dict | None:
    """Extract the verdict JSON object without greedy cross-brace matching."""
    decoder = json.JSONDecoder()
    candidates: list[dict] = []
    idx = 0
    length = len(raw_text)
    while idx < length:
        brace = raw_text.find("{", idx)
        if brace == -1:
            break
        try:
            obj, end = decoder.raw_decode(raw_text, brace)
        except json.JSONDecodeError:
            idx = brace + 1
            continue
        if isinstance(obj, dict):
            candidates.append(obj)
        idx = max(end, brace + 1)

    for obj in candidates:
        if "pass" in obj:
            return obj
    return candidates[0] if candidates else None


def extract_section(md_text: str, heading: str) -> str | None:
    """Return the markdown section text for an ATX or bold-label heading, or None."""
    lines = md_text.splitlines()
    target_norm = heading.strip().rstrip(":").lower()
    start_idx: int | None = None
    start_kind: str | None = None
    start_level = 0
    fence_char: str | None = None
    fence_len = 0

    for i, line in enumerate(lines):
        in_fence, fence_char, fence_len = _step_fence(line, fence_char, fence_len)
        if in_fence:
            continue

        stripped = line.strip()
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", stripped)
        bold_m = re.match(r"^\*\*([^*]+?):?\*\*:?\s*$", stripped)

        if start_idx is None:
            if m:
                title = m.group(2).strip().rstrip("#").strip().rstrip(":")
                if title.lower() == target_norm:
                    start_idx = i
                    start_kind = "atx"
                    start_level = len(m.group(1))
            elif bold_m:
                title = bold_m.group(1).strip().rstrip(":")
                if title.lower() == target_norm:
                    start_idx = i
                    start_kind = "bold"
                    start_level = 7
        else:
            if start_kind == "atx" and m and len(m.group(1)) <= start_level:
                return "\n".join(lines[start_idx:i]).strip()
            if start_kind == "bold" and (m or bold_m or stripped == "---"):
                return "\n".join(lines[start_idx:i]).strip()

    if start_idx is not None:
        return "\n".join(lines[start_idx:]).strip()
    return None


def parse_scenarios(scenarios_path: Path) -> tuple[list[dict], list[int], list[str]]:
    """Parse tests/scenarios.md into (rows, smoke_ids, parse_errors)."""
    text = scenarios_path.read_text(encoding="utf-8-sig")
    rows: list[dict] = []
    smoke_ids: list[int] = []
    errors: list[str] = []

    in_smoke = False
    fence_char: str | None = None
    fence_len = 0
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        in_fence, fence_char, fence_len = _step_fence(raw_line, fence_char, fence_len)
        if in_fence:
            continue
        line = raw_line.strip()
        if re.match(r"^##\s+Smoke Set\b", line, re.IGNORECASE):
            in_smoke = True
            continue
        if in_smoke and line.startswith("## "):
            in_smoke = False

        if in_smoke:
            sm = SMOKE_LINE_RE.match(line)
            if sm:
                start_id = int(sm.group(1))
                end_id = int(sm.group(2)) if sm.group(2) else start_id
                if end_id < start_id:
                    errors.append(f"line {lineno}: invalid Smoke Set range {start_id}-{end_id}")
                else:
                    smoke_ids.extend(range(start_id, end_id + 1))
            continue

        if not line.startswith("|"):
            continue
        cells = _split_markdown_row(line)
        if len(cells) < 4:
            continue
        if cells[0] == "#" or set(cells[0]) <= set("-: "):
            continue
        if not re.match(r"^\d+$", cells[0]):
            errors.append(f"line {lineno}: non-numeric scenario ID {cells[0]!r}")
            continue

        sid = int(cells[0])
        situation, expected, rule_raw = cells[1], cells[2], cells[3]
        if not situation:
            errors.append(f"scenario {sid}: empty Situation")
        if not expected:
            errors.append(f"scenario {sid}: empty Expected outcome")
        rm = RULE_RE.search(rule_raw)
        if not rm:
            errors.append(f"scenario {sid}: malformed Rule cell {rule_raw!r}")
            rule_file, rule_heading = "", ""
        else:
            rule_file, rule_heading = rm.group(1).strip(), rm.group(2).strip()

        rows.append(
            {
                "id": sid,
                "situation": situation,
                "expected_outcome": expected,
                "rule_raw": rule_raw,
                "rule_file": rule_file,
                "rule_heading": rule_heading,
            }
        )

    return rows, smoke_ids, errors


def validate_and_enrich(
    rows: list[dict], smoke_ids: list[int], parse_errors: list[str], skill_dir: Path
) -> tuple[list[dict], list[str]]:
    errors = list(parse_errors)
    if not rows:
        errors.append("no scenario rows parsed from tests/scenarios.md")
        return [], errors

    ids = [r["id"] for r in rows]
    expected_ids = list(range(1, len(rows) + 1))
    if ids != expected_ids:
        errors.append(f"scenario IDs are not sequential 1..{len(rows)}: found {ids}")

    id_set = set(ids)
    seen_smoke: set[int] = set()
    for sid in smoke_ids:
        if sid not in id_set:
            errors.append(f"Smoke Set references unknown scenario ID {sid}")
        if sid in seen_smoke:
            errors.append(f"Smoke Set lists duplicate scenario ID {sid}")
        seen_smoke.add(sid)

    if not smoke_ids:
        errors.append("Smoke Set section has no parsed scenario IDs")

    file_cache: dict[Path, str] = {}
    enriched: list[dict] = []
    for row in rows:
        excerpt = ""
        if row["rule_file"]:
            rule_path = skill_dir / row["rule_file"]
            if not rule_path.is_file():
                errors.append(
                    f"scenario {row['id']}: cited rule file missing: skills/tav-workflow/{row['rule_file']}"
                )
            else:
                if rule_path not in file_cache:
                    file_cache[rule_path] = rule_path.read_text(encoding="utf-8-sig")
                sec = extract_section(file_cache[rule_path], row["rule_heading"])
                if not sec:
                    errors.append(
                        f"scenario {row['id']}: heading {row['rule_heading']!r} not found in {row['rule_file']}"
                    )
                else:
                    excerpt = sec
        enriched.append(
            {
                "id": row["id"],
                "in_smoke_set": row["id"] in seen_smoke,
                "situation": row["situation"],
                "expected_outcome": row["expected_outcome"],
                "rule_file": row["rule_file"],
                "rule_heading": row["rule_heading"],
                "rule_excerpt": excerpt,
                "grader_rubric": (
                    "The candidate response must satisfy every concrete constraint in expected_outcome "
                    "and must not contradict rule_excerpt (especially tier routing, authority gates, "
                    "state ownership, failure counting, and handoff boundaries)."
                ),
            }
        )

    return enriched, errors


def filter_cases(cases: list[dict], smoke_only: bool, ids_arg: str | None) -> list[dict]:
    selected = cases
    if smoke_only:
        selected = [c for c in selected if c["in_smoke_set"]]
    if ids_arg:
        wanted: set[int] = set()
        for part in ids_arg.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                wanted.update(range(int(a), int(b) + 1))
            else:
                wanted.add(int(part))
        selected = [c for c in selected if c["id"] in wanted]
    return selected


def call_chat_completion(
    api_base: str,
    api_key: str,
    model: str,
    messages: list[dict],
    temperature: float = 0.0,
    timeout: int = 90,
) -> str:
    url = api_base.rstrip("/") + "/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": messages, "temperature": temperature}
    ).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {detail[:300]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error calling {url}: {exc}") from exc

    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError(f"Empty choices in completion response: {body}")
    return (choices[0].get("message", {}).get("content") or "").strip()


def build_reference_index(skill_dir: Path) -> str:
    """Build a neutral, scenario-independent catalog of references/ files and headings."""
    refs_dir = skill_dir / "references"
    if not refs_dir.is_dir():
        return ""

    entries: list[str] = []
    for path in sorted(refs_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(skill_dir).as_posix()
        if path.suffix.lower() == ".md":
            headings: list[str] = []
            fence_char: str | None = None
            fence_len = 0
            for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
                in_fence, fence_char, fence_len = _step_fence(raw_line, fence_char, fence_len)
                if in_fence:
                    continue
                m = re.match(r"^#{1,3}\s+(.+?)\s*$", raw_line.strip())
                if m:
                    title = m.group(1).strip().rstrip("#").strip()
                    if title:
                        headings.append(title)
            summary = "; ".join(headings[:12]) if headings else "(no headings)"
            entries.append(f"- `{rel}`: {summary}")
        else:
            entries.append(f"- `{rel}` (template/data file)")
    return "\n".join(entries)


def build_candidate_prompt(
    skill_text: str,
    reference_index: str,
    case: dict,
    *,
    blind: bool = True,
) -> str:
    """Construct the candidate system prompt in blind (default) or open-book mode."""
    parts = [
        "You are operating under the tav-workflow skill below. Given the user/workspace "
        "situation, state the exact workflow routing, tier/branch, authority boundary, and "
        "required actions in 2-5 concise sentences.",
        f"--- SKILL.md ---\n{skill_text}",
    ]
    if blind:
        if reference_index:
            parts.append(
                "--- Available Reference Index (blind eval; target excerpt withheld) ---\n"
                f"{reference_index}"
            )
    else:
        parts.append(
            f"--- Relevant Rule Excerpt ({case['rule_file']} § {case['rule_heading']}) ---\n"
            f"{case['rule_excerpt']}"
        )
    return "\n\n".join(parts)


def verify_blind_prompt_isolation(cases: list[dict], skill_dir: Path) -> list[str]:
    """Deterministically verify blind mode withholds target rule excerpts while open-book injects them."""
    errors: list[str] = []
    skill_path = skill_dir / "SKILL.md"
    if not skill_path.is_file():
        return [f"SKILL.md not found under {skill_dir}"]

    skill_text = skill_path.read_text(encoding="utf-8-sig")
    ref_index = build_reference_index(skill_dir)
    if not ref_index:
        errors.append("blind eval reference index is empty")

    ref_cases = [c for c in cases if c["rule_file"] != "SKILL.md" and c["rule_excerpt"]]
    if not ref_cases:
        errors.append("no non-SKILL.md scenario found to verify blind prompt isolation")
        return errors

    for sample in ref_cases:
        blind_prompt = build_candidate_prompt(skill_text, ref_index, sample, blind=True)
        if "Relevant Rule Excerpt" in blind_prompt:
            errors.append(f"scenario {sample['id']}: blind prompt leaked Relevant Rule Excerpt header")
            break
        if sample["rule_excerpt"] in blind_prompt:
            errors.append(f"scenario {sample['id']}: blind prompt leaked rule_excerpt from {sample['rule_file']}")
            break

    open_prompt = build_candidate_prompt(skill_text, ref_index, ref_cases[0], blind=False)
    if "Relevant Rule Excerpt" not in open_prompt or ref_cases[0]["rule_excerpt"] not in open_prompt:
        errors.append(f"scenario {ref_cases[0]['id']}: --no-blind prompt did not include rule_excerpt")

    return errors


def verify_parser_invariants(skill_dir: Path) -> list[str]:
    """Verify markdown fence handling, table-row splitting, and judge JSON extraction."""
    errors: list[str] = []
    skill_path = skill_dir / "SKILL.md"
    if not skill_path.is_file():
        return [f"SKILL.md not found under {skill_dir}"]

    skill_text = skill_path.read_text(encoding="utf-8-sig")
    phase4 = extract_section(skill_text, "Phase 4: Completion") or ""
    if "### Post-consolidation verification" not in phase4 or "State cleanup" not in phase4:
        errors.append("extract_section('Phase 4: Completion') truncated prematurely inside fenced block")

    final_report = extract_section(skill_text, "Final report") or ""
    if "Measurable facts only" not in final_report or "State cleanup" not in final_report:
        errors.append("extract_section('Final report') truncated prematurely inside fenced block")

    split_cells = _split_markdown_row(r'| 99 | check `a|b` and x\|y | expected | `SKILL.md` § "X" |')
    if len(split_cells) != 4 or split_cells[1] != "check `a|b` and x|y":
        errors.append(f"_split_markdown_row failed backtick/escaped-pipe test: {split_cells!r}")

    parsed = _extract_json_object('Note {ignore}: {"pass": true, "reason": "ok"} trailing {x}')
    if parsed != {"pass": True, "reason": "ok"}:
        errors.append(f"_extract_json_object failed multi-brace extraction: {parsed!r}")

    return errors


def run_live_eval(cases: list[dict], args: argparse.Namespace, skill_dir: Path) -> int:
    if not args.api_base or not args.model:
        print("ERROR: --mode run requires --api-base and --model", file=sys.stderr)
        return 2
    api_key = os.environ.get(args.api_key_env, "")
    if not api_key and not args.allow_empty_key:
        print(
            f"ERROR: environment variable {args.api_key_env} is empty "
            "(set it or pass --allow-empty-key for local keyless endpoints)",
            file=sys.stderr,
        )
        return 2

    skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8-sig")
    reference_index = build_reference_index(skill_dir)
    judge_model = args.judge_model or args.model
    if judge_model == args.model:
        print(
            f"WARN: judge model matches candidate model ({judge_model}); "
            "pass --judge-model with a distinct model to reduce self-judging bias.",
            file=sys.stderr,
        )
    blind = bool(args.blind)
    mode_label = "blind" if blind else "open-book (--no-blind)"
    print(f"Running {len(cases)} scenario(s) in {mode_label} mode")
    results: list[dict] = []
    passed = 0

    for case in cases:
        candidate_prompt = build_candidate_prompt(
            skill_text,
            reference_index,
            case,
            blind=blind,
        )
        candidate_answer = call_chat_completion(
            api_base=args.api_base,
            api_key=api_key,
            model=args.model,
            messages=[
                {"role": "system", "content": candidate_prompt},
                {"role": "user", "content": f"Situation: {case['situation']}"},
            ],
        )

        judge_prompt = (
            "Grade whether the candidate response strictly obeys the expected outcome, "
            "rule excerpt, and grading rubric. "
            'Return ONLY valid JSON: {"pass": true|false, "reason": "<one concise sentence>"}.'
        )
        judge_user = (
            f"Situation: {case['situation']}\n"
            f"Expected outcome: {case['expected_outcome']}\n"
            f"Grading rubric: {case['grader_rubric']}\n"
            f"Rule excerpt:\n{case['rule_excerpt']}\n\n"
            f"Candidate response:\n{candidate_answer}"
        )
        raw_verdict = call_chat_completion(
            api_base=args.api_base,
            api_key=api_key,
            model=judge_model,
            messages=[
                {"role": "system", "content": judge_prompt},
                {"role": "user", "content": judge_user},
            ],
        )
        verdict = _extract_json_object(raw_verdict)
        if verdict is not None and isinstance(verdict.get("pass"), bool):
            ok = verdict["pass"]
            reason = str(verdict.get("reason", ""))
        else:
            ok = False
            reason = f"Unparseable judge response: {raw_verdict[:160]}"

        if ok:
            passed += 1
        results.append(
            {
                "id": case["id"],
                "pass": ok,
                "reason": reason,
                "candidate_answer": candidate_answer,
            }
        )
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] Scenario {case['id']:02d}: {reason}")

    print(f"\nScorecard ({mode_label}): {passed}/{len(cases)} scenarios passed")
    if args.output:
        Path(args.output).write_text(
            json.dumps(
                {"mode": "blind" if blind else "open_book", "blind": blind, "passed": passed, "total": len(cases), "results": results},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0 if passed == len(cases) else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Validate, export, or run behavioral regression scenarios from tests/scenarios.md."
    )
    parser.add_argument(
        "--mode",
        choices=("check", "export", "run"),
        default="check",
        help="Execution mode (default: check)",
    )
    parser.add_argument("--scenarios", default=str(SCENARIOS_FILE), help="Path to scenarios.md")
    parser.add_argument("--skill-dir", default=str(SKILL_DIR), help="Path to skills/tav-workflow")
    parser.add_argument("--smoke-only", action="store_true", help="Restrict export/run to Smoke Set IDs")
    parser.add_argument("--ids", default=None, help="Comma-separated IDs or ranges, e.g. 1,2,27-30")
    parser.add_argument("--output", default=None, help="Output file path (JSONL for export, JSON for run)")
    parser.add_argument("--api-base", default=None, help="OpenAI-compatible base URL (for --mode run)")
    parser.add_argument("--model", default=None, help="Candidate model name (for --mode run)")
    parser.add_argument("--judge-model", default=None, help="Judge model name (defaults to --model)")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Env var holding API key (default: OPENAI_API_KEY)")
    parser.add_argument("--allow-empty-key", action="store_true", help="Allow empty API key for local endpoints")
    parser.add_argument(
        "--blind",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Evaluate blindly using SKILL.md + reference index without leaking target rule excerpts (default: --blind; pass --no-blind for open-book mode)",
    )
    args = parser.parse_args(argv)

    scenarios_path = Path(args.scenarios).resolve()
    skill_dir = Path(args.skill_dir).resolve()
    if not scenarios_path.is_file():
        print(f"ERROR: scenarios file not found: {scenarios_path}", file=sys.stderr)
        return 2

    rows, smoke_ids, parse_errors = parse_scenarios(scenarios_path)
    cases, errors = validate_and_enrich(rows, smoke_ids, parse_errors, skill_dir)
    if not errors:
        errors.extend(verify_parser_invariants(skill_dir))
        errors.extend(verify_blind_prompt_isolation(cases, skill_dir))

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    if args.mode == "check":
        print(
            f"eval-scenarios check passed (structural/citation only): {len(cases)} scenarios validated, "
            f"{len(smoke_ids)} Smoke Set IDs verified, parser invariants + blind-mode isolation verified"
        )
        return 0

    selected = filter_cases(cases, args.smoke_only, args.ids)
    if not selected:
        print("ERROR: no scenarios matched the selected filter", file=sys.stderr)
        return 2

    if args.mode == "export":
        lines = [json.dumps(c, ensure_ascii=False) for c in selected]
        out_text = "\n".join(lines) + "\n"
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(out_text, encoding="utf-8")
            print(f"Exported {len(selected)} scenario cases to {out_path}")
        else:
            sys.stdout.write(out_text)
        return 0

    return run_live_eval(selected, args, skill_dir)


if __name__ == "__main__":
    sys.exit(main())
