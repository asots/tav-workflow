#requires -Version 5.1
# TAV Workflow documentation self-check (structural invariants only).
# Verifies version consistency (single source = SKILL.md frontmatter), README link
# integrity, two-way SKILL.md file references, state.json validity, section citations,
# the cross-repo spec-tav/v1 contract, and the decision-note contract shared with
# write-notes-like-deepseek. The skill lives in skills/tav-workflow/.
# Run: pwsh scripts/verify.ps1 [-SpecPath <spec-driven-develop-repo>] [-DshPath <write-notes-like-deepseek-repo>]

param(
  [string]$SpecPath = '',
  [string]$DshPath = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if ($SpecPath -eq '') { $SpecPath = Join-Path (Split-Path -Parent $root) 'spec-driven-develop' }
if ($DshPath -eq '') { $DshPath = Join-Path (Split-Path -Parent $root) 'write-notes-like-deepseek' }
$skillDir = Join-Path $root 'skills/tav-workflow'
$script:fail = 0

function Fail($msg) { Write-Host "FAIL: $msg" -ForegroundColor Red; $script:fail++ }
function Ok($msg)   { Write-Host "OK:   $msg" -ForegroundColor Green }
function Read-Text([string]$path) { Get-Content $path -Raw -Encoding UTF8 }

# Return one Markdown section, including its heading, without adjacent peers.
# Ignores headings inside fenced code blocks (``` / ~~~).
function Get-Section([string]$text, [string]$heading) {
  $lines = $text -split "`r?`n"
  $start = -1
  $fenceChar = $null
  $fenceLen = 0
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($null -eq $fenceChar) {
      if ($line -match '^\s{0,3}(`{3,}|~{3,})(.*)$') {
        $marker = $Matches[1]; $info = $Matches[2]
        if (-not ($marker[0] -eq '`' -and $info.Contains('`'))) {
          $fenceChar = $marker[0]; $fenceLen = $marker.Length; continue
        }
      }
    } else {
      if ($line -match ('^\s{0,3}' + [regex]::Escape([string]$fenceChar) + '{' + $fenceLen + ',}\s*$')) {
        $fenceChar = $null; $fenceLen = 0
      }
      continue
    }
    if ($line -match ('^(#{1,6})\s+' + [regex]::Escape($heading) + '\s*$')) { $start = $i; break }
  }
  if ($start -lt 0) { return $null }
  $level = ($lines[$start] -replace '^(#+).*$', '$1').Length
  $end = $lines.Count
  $fenceChar = $null
  $fenceLen = 0
  for ($i = $start + 1; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($null -eq $fenceChar) {
      if ($line -match '^\s{0,3}(`{3,}|~{3,})(.*)$') {
        $marker = $Matches[1]; $info = $Matches[2]
        if (-not ($marker[0] -eq '`' -and $info.Contains('`'))) {
          $fenceChar = $marker[0]; $fenceLen = $marker.Length; continue
        }
      }
    } else {
      if ($line -match ('^\s{0,3}' + [regex]::Escape([string]$fenceChar) + '{' + $fenceLen + ',}\s*$')) {
        $fenceChar = $null; $fenceLen = 0
      }
      continue
    }
    if ($line -match '^(#{1,6})\s' -and $Matches[1].Length -le $level) { $end = $i; break }
  }
  return ($lines[$start..($end - 1)] -join "`n").Trim()
}

# Resolve a working Python 3 interpreter (skips WindowsApps Store stubs that fail --version).
function Resolve-Python {
  foreach ($candidate in @('python3', 'python')) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    try {
      $null = & $cmd.Source --version 2>&1
      if ($LASTEXITCODE -eq 0) { return $cmd.Source }
    } catch { }
  }
  return $null
}

# True when $text has a heading named exactly $anchor (optionally followed by a
# parenthetical qualifier), or a line-leading label, plain or bold, then ':' or '('.
function Test-Anchor([string]$text, [string]$anchor) {
  $a = [regex]::Escape($anchor)
  if ($text -match ('(?m)^#{1,6}\s+' + $a + '(\s+\([^)]*\))?\s*$')) { return $true }
  return ($text -match ('(?m)^\s*(?:[-*]\s+|\d+\.\s+)?(?:\*\*)?' + $a + '(?:\*\*)?\s*[:(]'))
}

# 1. SKILL.md frontmatter metadata.version is the single source of truth
$skillPath = Join-Path $skillDir 'SKILL.md'
$skill = Read-Text $skillPath
$frontmatter = if ($skill -match '(?s)^---\r?\n(.*?)\r?\n---') { $Matches[1] } else { '' }
$verMatch = [regex]::Match($frontmatter, '(?m)^metadata:[ \t]*\r?\n(?:[ \t]+.*\r?\n)*?[ \t]+version:[ \t]*(\S+)')
if (-not $verMatch.Success) { Fail 'SKILL.md frontmatter missing metadata.version'; $skillVer = '<none>' }
else { $skillVer = $verMatch.Groups[1].Value.Trim(); Ok "SKILL.md metadata.version = $skillVer (source of truth)" }
if ($frontmatter -match '(?m)^version:') { Fail 'SKILL.md frontmatter has a top-level version field; keep it in metadata.version' }

# 1b. Real YAML frontmatter syntax validation (catches unquoted ": " in plain scalars that regexes miss)
$pyCmd = Resolve-Python
if (-not $pyCmd) {
  Fail 'python interpreter not found to validate SKILL.md YAML frontmatter'
} else {
  $yamlCheck = @'
import re, sys
from pathlib import Path

def check_skill(path_str: str) -> list[str]:
    errs: list[str] = []
    text = Path(path_str).read_text(encoding='utf-8')
    m = re.match(r'^---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.DOTALL)
    if not m:
        return [f'{path_str}: missing YAML frontmatter delimiters']
    fm = m.group(1)
    # Zero-dep YAML 1.2 plain-scalar guard (mirrors strict skills CLI parser)
    in_block = False
    block_indent = 0
    for idx, line in enumerate(fm.splitlines(), start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        indent = len(line) - len(line.lstrip(' '))
        if in_block:
            if indent > block_indent:
                continue
            in_block = False
        kv = re.match(r'^( *)([A-Za-z0-9_-]+):(?:[ \t]+(.*))?$', line)
        if not kv:
            continue
        val = (kv.group(3) or '').strip()
        if val in ('>', '>-', '>+', '|', '|-', '|+'):
            in_block = True
            block_indent = len(kv.group(1))
            continue
        if val and val[0] not in ('"', "'", '[', '{') and (': ' in val or val.endswith(':')):
            errs.append(f'{path_str}:{idx}: unquoted plain scalar contains ": " or trailing ":" (use >- block scalar or quotes)')
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml is not None:
        try:
            data = yaml.safe_load(fm)
        except Exception as exc:
            errs.append(f'{path_str}: YAML parse error: {exc}')
            return errs
        if not isinstance(data, dict):
            errs.append(f'{path_str}: frontmatter must parse to a mapping')
        else:
            for req in ('name', 'description'):
                if not isinstance(data.get(req), str) or not data[req].strip():
                    errs.append(f'{path_str}: frontmatter missing non-empty string "{req}"')
            meta = data.get('metadata')
            if not isinstance(meta, dict) or not str(meta.get('version', '')).strip():
                errs.append(f'{path_str}: frontmatter missing metadata.version')
    return errs

all_errs: list[str] = []
for arg in sys.argv[1:]:
    all_errs.extend(check_skill(arg))
if all_errs:
    for e in all_errs:
        print(e)
    sys.exit(1)
'@
  $yamlOut = & $pyCmd -B -c $yamlCheck $skillPath 2>&1
  if ($LASTEXITCODE -ne 0) {
    Fail "SKILL.md YAML frontmatter invalid: $($yamlOut -join ' | ')"
  } else {
    Ok 'SKILL.md YAML frontmatter parses cleanly'
  }
}

# 2. Every other version mention must match
# Non-ASCII pattern text is built from char codes so this script stays pure
# ASCII: Windows PowerShell 5.1 reads BOM-less scripts in the ANSI codepage and
# would otherwise mangle embedded CJK/em-dash literals under a GBK locale.
$zhVer = [string][char]0x7248 + [string][char]0x672C  # CJK word for "version"
$fwColon = [string][char]0xFF1A                        # fullwidth colon
$statePath = Join-Path $skillDir 'references/templates/state.json'
$checks = @(
  @{ file='README.md';       pat='\*\*Version\*\*:\s*(.+)'; label='**Version**' },
  @{ file='README.md';       pat='\*\*TAV Workflow v(.+?)\*\*'; label='footer v' },
  @{ file='README.zh-CN.md'; pat="\*\*$zhVer\*\*$fwColon\s*(.+)"; label="**$zhVer**" },
  @{ file='README.zh-CN.md'; pat='\*\*TAV Workflow v(.+?)\*\*'; label='footer v' },
  @{ file=$statePath;        pat='"version":\s*"(.+)"'; label='state.json version field' }
)
foreach ($c in $checks) {
  $t = Read-Text $c.file
  if ($t -match $c.pat) {
    $v = $Matches[1].Trim()
    if ($v -ne $skillVer) { Fail "$($c.label) = '$v' != SKILL.md '$skillVer'" }
    else { Ok "$($c.label) = $v" }
  } else { Fail "$($c.label) line not found" }
}

if ((Read-Text 'CHANGELOG.md') -notmatch ('(?m)^## Version ' + [regex]::Escape($skillVer) + ' \(')) {
  Fail "CHANGELOG.md has no entry for current version $skillVer"
} else { Ok "CHANGELOG.md records current version $skillVer" }

try {
  $state = Read-Text $statePath | ConvertFrom-Json
  Ok 'state.json template is valid JSON'
  foreach ($field in 'owner_session_id','coordinator_session_id','workspace_path','branch','owned_write_paths','last_handoff','next_action') {
    if (-not $state.coordination.PSObject.Properties[$field]) { Fail "state.json coordination is missing '$field'" }
  }
  if (-not $state.coordination.owner_session_id -or -not $state.coordination.coordinator_session_id -or @($state.coordination.owned_write_paths).Count -eq 0) {
    Fail 'state.json coordination example must identify an owner, coordinator, and at least one owned path'
  }
} catch {
  Fail "state.json template is invalid JSON: $($_.Exception.Message)"
}

# 2b. Example snippets that embed state JSON must not drift from the skill version
foreach ($example in Get-ChildItem (Join-Path $skillDir 'examples') -Filter '*.md') {
  foreach ($m in [regex]::Matches((Read-Text $example.FullName), '"version"\s*:\s*"([^"]+)"')) {
    $v = $m.Groups[1].Value.Trim()
    if ($v -ne $skillVer) { Fail "$($example.Name) embedded version = '$v' != SKILL.md '$skillVer'" }
    else { Ok "$($example.Name) embedded version = $v" }
  }
}

# 3. README relative links resolve to existing files
foreach ($r in 'README.md','README.zh-CN.md') {
  $failsBefore = $script:fail
  foreach ($m in [regex]::Matches((Read-Text $r), '\]\(([^)]+)\)')) {
    $target = $m.Groups[1].Value
    if ($target -match '^https?://' -or $target -match '^#') { continue }
    if (-not (Test-Path (Join-Path $root ($target -replace '#.*$','')))) { Fail "$r -> $target (missing)" }
  }
  if ($script:fail -eq $failsBefore) { Ok "$r internal links resolved" }
}

# 4. SKILL.md and the references/ + examples/ + scripts/ trees agree in both directions:
# every named file exists, and every file on disk is named (an unnamed file is unreachable)
$failsBefore = $script:fail
$named = @([regex]::Matches($skill, '(?:references|examples|scripts)/[\w\-./]+\.(?:md|json|py)') | ForEach-Object { $_.Value } | Sort-Object -Unique)
foreach ($n in $named) {
  if (-not (Test-Path (Join-Path $skillDir $n))) { Fail "SKILL.md names missing file: $n" }
}
$base = (Resolve-Path $skillDir).Path.TrimEnd('\', '/')
$skillTrees = @('references', 'examples', 'scripts') | ForEach-Object { Join-Path $skillDir $_ } | Where-Object { Test-Path $_ }
foreach ($f in Get-ChildItem -Path $skillTrees -Recurse -File | Where-Object { $_.FullName -notmatch '[\\/]__pycache__[\\/]' -and $_.Extension -notin '.pyc', '.pyo' }) {
  $rel = $f.FullName.Substring($base.Length + 1) -replace '\\', '/'
  if ($named -notcontains $rel) { Fail "file not named in SKILL.md: $rel" }
}
if ($script:fail -eq $failsBefore) { Ok "SKILL.md names all $($named.Count) references/examples/scripts files, and all exist" }

# 5. Every rule cited in tests/scenarios.md names a heading that still exists
$sect = [string][char]0x00A7  # section sign, kept out of literals for ANSI-codepage safety
$rows = [regex]::Matches((Read-Text 'tests/scenarios.md'), "(?m)\|\s*``([^``]+)``\s*$sect\s*""([^""]+)""\s*\|\s*$")
if ($rows.Count -eq 0) { Fail 'tests/scenarios.md has no rule citations' }
else {
  $failsBefore = $script:fail
  foreach ($row in $rows) {
    $file = Join-Path $skillDir $row.Groups[1].Value
    $heading = $row.Groups[2].Value
    if (-not (Test-Path $file)) { Fail "scenario cites missing file: $($row.Groups[1].Value)" }
    elseif (-not (Test-Anchor (Read-Text $file) $heading)) { Fail "scenario cites missing heading: $($row.Groups[1].Value) '$heading'" }
  }
  if ($script:fail -eq $failsBefore) { Ok "tests/scenarios.md: $($rows.Count) rule citations resolve" }
}

# 5b. Every quoted section citation inside the skill resolves: `references/x.md` "Name"
# or `SKILL.md` <section sign> "Name" (several names may follow one path, joined by and/or/commas)
$cite = '`((?:references|examples)/[\w\-./]+\.md|SKILL\.md)`\s*(?:' + $sect + '\s*)?((?:"[^"\r\n]+"(?:\s*(?:,|and|or)\s*)?)+)'
$docs = @(Get-Item (Join-Path $skillDir 'SKILL.md')) + @(Get-ChildItem -Path @((Join-Path $skillDir 'references'), (Join-Path $skillDir 'examples')) -Recurse -Filter '*.md')
$failsBefore = $script:fail
$citeCount = 0
foreach ($doc in $docs) {
  foreach ($m in [regex]::Matches((Read-Text $doc.FullName), $cite)) {
    $target = Join-Path $skillDir $m.Groups[1].Value
    if (-not (Test-Path $target)) { Fail "$($doc.Name) cites missing file: $($m.Groups[1].Value)"; continue }
    $targetText = Read-Text $target
    foreach ($q in [regex]::Matches($m.Groups[2].Value, '"([^"]+)"')) {
      $citeCount++
      if (-not (Test-Anchor $targetText $q.Groups[1].Value)) { Fail "$($doc.Name) cites missing section: $($m.Groups[1].Value) '$($q.Groups[1].Value)'" }
    }
  }
}
if ($script:fail -eq $failsBefore) { Ok "$citeCount section citations in SKILL.md, references/, and examples/ resolve" }

$interop = Read-Text (Join-Path $skillDir 'references/spec-driven-interop.md')
$guide = Read-Text (Join-Path $skillDir 'references/implementation-guide.md')
$handoff = Read-Text (Join-Path $skillDir 'references/templates/verifier-output.md')
$tavOwnership = $skill + $guide + $interop
$ownershipBefore = $script:fail
foreach ($fp in 'one named active writer', 'do not assign code-file ownership', 'State-file separation alone does not isolate code edits', 'explicit handoff or user reassignment', 'verifies workspace status/diff and untracked paths', 'not another task record', 'do not create a second durable sprint ledger') {
  if (-not $tavOwnership.Contains($fp)) { Fail "multi-session TAV ownership contract missing: '$fp'" }
}
foreach ($fp in 'Session Assignment', 'Owned write paths', 'Session Handoff', 'Changed and untracked paths', 'Next action/owner') {
  if (-not $handoff.Contains($fp)) { Fail "Verifier session handoff missing '$fp'" }
}
if ($script:fail -eq $ownershipBefore) { Ok 'TAV task owner, workspace, and handoff contract is present' }

# 6. Cross-repo handoff contract with spec-driven-develop
$specSkillPath = Join-Path $SpecPath 'plugins/spec-driven-develop/skills/spec-driven-develop/SKILL.md'
if (-not (Test-Path $specSkillPath)) {
  $msg = "spec-driven-develop not found at '$SpecPath' - cross-repo contract checks skipped (pass -SpecPath to enable)"
  if ($env:CI -eq 'true') { Fail $msg } else { Write-Host "WARN: $msg" -ForegroundColor Yellow }
} else {
  $specSkill = Read-Text $specSkillPath
  $em = [string][char]0x2014  # em dash, kept out of literals for ANSI-codepage safety
  $fallback = "A refactor confined to one module $em however messy $em stays at L1 (TAV territory) when fewer than two escalation signals hold and the high-risk orchestration exception does not apply."
  if ($skill -notlike "*$fallback*" -or $specSkill -notlike "*$fallback*") {
    Fail 'L2 fallback sentence is not verbatim-identical across repos'
  } else { Ok 'L2 fallback sentence is verbatim-identical across repos' }

  $interopPath = Join-Path $skillDir 'references/spec-driven-interop.md'
  $interop = if (Test-Path $interopPath) { Read-Text $interopPath } else { '' }
  $canonicalPayload = 'Outcome, Rework, Plan returns, Unplanned dependencies, and Focused S.U.P.E.R result'
  if ($interop -notlike "*$canonicalPayload*" -or $specSkill -notlike "*$canonicalPayload*") {
    Fail 'execution-event payload is not canonical on both sides of the handoff'
  } else { Ok 'execution-event payload is canonical on both sides of the handoff' }

  $statePattern = '(?ms)\*\*State ownership:\*\*\s*(.*?)(?=\r?\n\*\*Session handoff:\*\*|\r?\n---|\z)'
  $tavStateMatch = [regex]::Match($interop, $statePattern)
  $specStateMatch = [regex]::Match($specSkill, $statePattern)
  if (-not $tavStateMatch.Success -or -not $specStateMatch.Success) {
    Fail 'state ownership block missing from one side of the handoff'
  } else {
    $tavState = ($tavStateMatch.Groups[1].Value -replace "`r", '').Trim()
    $specState = ($specStateMatch.Groups[1].Value -replace "`r", '').Trim()
    if ($tavState -ne $specState) { Fail 'state ownership block differs across repos' }
    else { Ok 'three-layer state ownership block is mirrored across repos' }
  }

  $handoffMatch = [regex]::Match($interop, '(?ms)\*\*Session handoff:\*\*\s*(.*?)\z')
  $specParallelPath = Join-Path (Join-Path $SpecPath 'plugins/spec-driven-develop/skills/spec-driven-develop') 'references/parallel-protocol.md'
  $specParallel = if (Test-Path $specParallelPath) { Read-Text $specParallelPath } else { '' }
  $handoffBefore = $script:fail
  if (-not $handoffMatch.Success) {
    Fail 'TAV spec-driven-interop.md missing **Session handoff:** block'
  } else {
    $sessionHandoff = $handoffMatch.Groups[1].Value
    foreach ($fp in 'one active execution-state writer', 'owner_session_id', 'resolved workspace and branch', 'untracked paths', 'do not create a second durable sprint ledger') {
      if (-not $sessionHandoff.Contains($fp)) { Fail "TAV session handoff missing '$fp'" }
    }
  }
  foreach ($fp in '## Independent Conversation Coordination', 'The conversation continuing the run is the **coordinator**', 'SESSION: <project> | run: <run-id>', 'serialized behind one named owner', 'never remove another session''s workspace') {
    if (-not $specParallel.Contains($fp)) { Fail "SDD cross-session contract missing '$fp'" }
  }
  if ($script:fail -eq $handoffBefore) { Ok 'TAV session handoff matches SDD coordinator, workspace, and status contract' }

  # Structural routing-contract checks, not executable tests of agent decisions.
  # The default threshold remains; the bounded exception must be mirrored intact.
  # Walk tests/scenarios.md separately to assess whether outcomes follow the rules.
  $specFront = if ($specSkill -match '(?s)^---\r?\n(.*?)\r?\n---') { $Matches[1] } else { '' }
  $failsBefore = $script:fail
  if (-not $frontmatter.Contains('at least two')) { Fail 'tav description lost the at-least-two L2 threshold' }
  if (-not $specFront.Contains('at least two')) { Fail 'spec description lost the at-least-two L2 threshold' }
  $routingSections = @(
    @{ Name = 'tav'; Text = (Get-Section $skill 'L2 Escalation Signals') },
    @{ Name = 'spec'; Text = (Get-Section $specSkill 'Escalation Signals') }
  )
  foreach ($routing in $routingSections) {
    if (-not $routing.Text) { Fail "$($routing.Name) L2 escalation section missing"; continue }
    if (-not $routing.Text.Contains('**at least two**')) { Fail "$($routing.Name) L2 escalation section lost its default threshold" }
    if (-not $routing.Text.Contains('High-Risk Orchestration Exception')) { Fail "$($routing.Name) L2 escalation section does not route to the bounded exception" }
    if ($routing.Text -match 'only when\s+\*\*at least two\*\*|Do not choose L2 unless at least two') { Fail "$($routing.Name) L2 escalation section still excludes its documented exception" }
  }
  if ($script:fail -eq $failsBefore) { Ok 'default at-least-two threshold and exception routing are documented on both sides' }

  $exceptionHeading = 'High-Risk Orchestration Exception'
  $tavException = Get-Section $skill $exceptionHeading
  $specException = Get-Section $specSkill $exceptionHeading
  $failsBefore = $script:fail
  if (-not $tavException -or -not $specException) { Fail 'high-risk orchestration exception missing from one side of the routing contract' }
  else {
    if ($tavException -cne $specException) { Fail 'high-risk orchestration exception differs across repos' }
    foreach ($fp in @(
      'only when **both** conditions hold',
      '1. The work involves an irreversible data transformation, a staged production cutover, or a multi-version protocol/schema transition.',
      '2. Safe acceptance, compatibility ordering, or rollback/forward recovery cannot be bounded within a single coherent TAV cycle and requires separately verifiable stages.',
      'Record evidence for both conditions',
      'High risk alone does not trigger L2',
      'a bounded, safely reversible security-sensitive change stays L1',
      'never authority',
      'still require their own explicit authorization'
    )) {
      if (-not $tavException.Contains($fp)) { Fail "high-risk orchestration exception lost a required boundary: '$fp'" }
    }
  }
  if ($script:fail -eq $failsBefore) { Ok 'high-risk exception is mirrored with both conditions, L1 boundary, and separate authority (structural check only)' }

  # Phase 0 must name the tombstone fields that spec's progress template defines
  $phase0 = [regex]::Match($skill, '(?ms)^## Phase 0: Continuity Check.*?(?=^## )').Value
  $progressPath = Join-Path $SpecPath 'plugins/spec-driven-develop/skills/spec-driven-develop/references/templates/progress.md'
  $progress = if (Test-Path $progressPath) { Read-Text $progressPath } else { '' }
  $failsBefore = $script:fail
  foreach ($fp in '**Workflow State**: archived', 'Pending Operations') {
    if (-not $phase0.Contains($fp)) { Fail "tav Phase 0 missing tombstone fingerprint: '$fp'" }
    if (-not $progress.Contains($fp)) { Fail "spec progress template missing tombstone fingerprint: '$fp'" }
  }
  if ($script:fail -eq $failsBefore) { Ok 'tombstone fields match between tav Phase 0 and the spec progress template' }
}

# 6b. change-classification.md must be byte-identical across the three skill repos
$ccTav = Join-Path $skillDir 'references/change-classification.md'
$ccSpec = Join-Path (Join-Path $SpecPath 'plugins/spec-driven-develop/skills/spec-driven-develop') 'references/change-classification.md'
$ccDsh = Join-Path (Join-Path $DshPath 'skills/write-notes-like-deepseek') 'references/change-classification.md'
$ccPaths = @($ccTav, $ccSpec, $ccDsh)
if (-not (Test-Path $ccTav)) { Fail 'tav change-classification.md missing' }
elseif (@($ccPaths | Where-Object { -not (Test-Path $_) }).Count -gt 0) {
  $msg = 'change-classification.md missing in a sibling repo - copy check skipped (pass -SpecPath/-DshPath to enable)'
  if ($env:CI -eq 'true') { Fail $msg } else { Write-Host "WARN: $msg" -ForegroundColor Yellow }
} else {
  $canon = (Read-Text $ccTav) -replace "`r`n", "`n"
  $failsBefore = $script:fail
  foreach ($p in @($ccSpec, $ccDsh)) {
    if (((Read-Text $p) -replace "`r`n", "`n") -cne $canon) { Fail "change-classification.md differs from the tav canonical copy: $p" }
  }
  $wsSharedCc = Join-Path (Split-Path -Parent (Split-Path -Parent $root)) 'shared-references/change-classification.md'
  if (Test-Path $wsSharedCc) {
    if (((Read-Text $wsSharedCc) -replace "`r`n", "`n") -cne $canon) { Fail "workspace shared-references/change-classification.md differs from the tav canonical copy: $wsSharedCc" }
  }
  if ($script:fail -eq $failsBefore) { Ok 'change-classification.md is byte-identical across the three skill repos (and workspace shared-references when present)' }
}

# 7. Decision-note contract with write-notes-like-deepseek: every .agents/notes/<folder>/
# this skill names must be a lifecycle (or the archive) that DSH's tree gate accepts
$dshSkillDir = Join-Path $DshPath 'skills/write-notes-like-deepseek'
$dshTreePath = Join-Path $dshSkillDir 'scripts/agent-note-tree.mjs'
if (-not (Test-Path $dshTreePath)) {
  $msg = "write-notes-like-deepseek not found at '$DshPath' - decision-note contract checks skipped (pass -DshPath to enable)"
  if ($env:CI -eq 'true') { Fail $msg } else { Write-Host "WARN: $msg" -ForegroundColor Yellow }
} else {
  $tree = Read-Text $dshTreePath
  $failsBefore = $script:fail
  if ((Read-Text (Join-Path $dshSkillDir 'SKILL.md')) -notmatch '(?m)^name:\s*write-notes-like-deepseek\s*$') { Fail 'DSH SKILL.md name is no longer write-notes-like-deepseek' }
  if (-not $tree.Contains("'.agents/notes'")) { Fail 'DSH tree gate no longer defaults to .agents/notes' }
  $life = [regex]::Match($tree, 'AGENT_NOTE_LIFECYCLES\s*=\s*\[([^\]]*)\]')
  $arch = [regex]::Match($tree, 'AGENT_NOTE_ARCHIVE\s*=\s*''([^'']+)''')
  if (-not $life.Success -or -not $arch.Success) { Fail 'DSH tree gate lifecycle or archive constant not found' }
  else {
    $allowed = @([regex]::Matches($life.Groups[1].Value, '''([^'']+)''') | ForEach-Object { $_.Groups[1].Value }) + $arch.Groups[1].Value
    foreach ($l in 'proposed', 'implemented', 'rejected', 'archived') {
      if ($allowed -notcontains $l) { Fail "DSH tree gate no longer accepts '$l', which the TAV decision-record rules name" }
    }
    foreach ($doc in $docs) {
      foreach ($m in [regex]::Matches((Read-Text $doc.FullName), '\.agents/notes/([a-z-]+)/')) {
        if ($allowed -notcontains $m.Groups[1].Value) { Fail "$($doc.Name) names unknown decision-note folder: .agents/notes/$($m.Groups[1].Value)/" }
      }
    }
  }
  if ($script:fail -eq $failsBefore) { Ok 'decision-note folders and lifecycles match the write-notes-like-deepseek tree gate' }
}

# 8. Owned-paths guardrail hook self-test
$pyCmd = Resolve-Python
$hookTest = Join-Path $root 'scripts/test-owned-paths-hook.py'
if (-not (Test-Path $hookTest)) {
  Fail "hook test script missing: $hookTest"
} else {
  if (-not $pyCmd) {
    Fail 'python interpreter not found to run scripts/test-owned-paths-hook.py'
  } else {
    $hookOut = & $pyCmd -B $hookTest 2>&1
    if ($LASTEXITCODE -ne 0) {
      Fail "scripts/test-owned-paths-hook.py failed: $($hookOut -join ' ')"
    } else {
      Ok "scripts/test-owned-paths-hook.py passed ($($hookOut | Select-Object -Last 1))"
    }
  }
}

# 9. Scenario eval harness offline check
$evalScript = Join-Path $root 'scripts/eval-scenarios.py'
if (-not (Test-Path $evalScript)) {
  Fail "scenario eval script missing: $evalScript"
} else {
  if (-not $pyCmd) {
    Fail 'python interpreter not found to run scripts/eval-scenarios.py'
  } else {
    $evalOut = & $pyCmd -B $evalScript --mode check 2>&1
    if ($LASTEXITCODE -ne 0) {
      Fail "scripts/eval-scenarios.py --mode check failed: $($evalOut -join ' ')"
    } else {
      Ok "scripts/eval-scenarios.py --mode check passed ($($evalOut | Select-Object -Last 1))"
    }
  }
}

if ($script:fail -gt 0) { Write-Host "`n$($script:fail) check(s) FAILED" -ForegroundColor Red; exit 1 }
Write-Host "`nAll checks passed" -ForegroundColor Green; exit 0
