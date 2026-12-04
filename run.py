#!/usr/bin/env python3
"""Tiger cub research loop: each run researches the stalest few funds via Claude Code (headless)."""
import argparse, json, re, subprocess, sys, threading, time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
FUNDS = ROOT / "funds.txt"                          # the funds to research, one per line
PROFILES = ROOT / "profiles"                        # one Markdown profile per fund
STATUS = ROOT / "status"
LAST_RESEARCHED = STATUS / "last_researched.json"   # when each fund was last researched
FAILURES = STATUS / "failures.md"                   # funds that failed and need a look
PASS_TIMEOUT = 1800  # seconds allowed for one research or fact-check pass

RESEARCH_PROMPT = """You are a buy-side research assistant building a sourced profile of a hedge fund.

Fund: {name}
Existing profile (may be empty). Improve it; never drop a sourced fact:

{existing}

Use web search and fetch the actual pages to answer:
1. Founders: background and prior firms (the Tiger Management link).
2. Current investment leadership: CIO, co-CIOs, key portfolio managers.
3. Investment style and philosophy, in the founders' own words where possible.
4. Stock selection process: what they look for, KPIs, checklists.
5. Size (latest regulatory AUM from Form ADV if possible) and status (active, closed, family office).
6. Publicly reported performance.
7. Best primary sources: interviews, talks, letters, podcast transcripts.

Rules:
- Every fact needs a source URL and a short exact quote from that page. No source, no fact.
- Prefer primary sources (firm site, SEC filings, transcripts) over aggregators.
- Size and performance: these are private firms, so figures differ by source and date and
  only need to be right in the ballpark. Give one figure from the source you trust most
  (the firm or a regulatory filing first, then established financial press), with its date.
  Citing a second source alongside it is fine; state both plainly.
- If sources disagree on other facts, state the better-supported version in plain words.
- Never label anything a "conflict flag", "timeline flag", "conflict" or "flag". Say what the
  sources say and move on.
- No warning signs or emoji anywhere in the profile.
- Put anything unverified or paywalled under "## Open questions".
- Output ONLY the Markdown profile. The first line must be "# {name}".
- No preamble, no note describing the profile or how it was compiled, and no dates of compilation.
- Report what you found, not what you failed to find. Do not write lines such as "no published
  KPI list was found"; if a section has little, write what is known and leave it short.
- Do not write "see Open questions" or any other pointer to that section.
"""

VERIFY_PROMPT = """You are a strict fact checker. Below is a profile of {name}.
For each fact, fetch its cited URL and check that the quote supports the claim.
Remove facts the source does not support and fix wrong numbers.
List anything removed or doubtful under "## Open questions".
Size and performance figures for private firms differ by source and date and only need to be
right in the ballpark: lead with the figure from the most trustworthy source and its date. A
second source alongside it is fine, stated plainly. Never label anything a "conflict flag",
"timeline flag", "conflict" or "flag", and do not open questions about competing figures.

Output rules:
- Output ONLY the corrected Markdown profile. The first line must be "# {name}".
- Do not say what you checked or changed, before or after the profile.
- No note describing the profile or how it was compiled, and no "Verified" or "Compiled" line.
- No warning signs or emoji anywhere in the profile.
- Report what you found, not what you failed to find. Do not write lines such as "no published
  KPI list was found"; if a section has little, write what is known and leave it short.
- Do not write "see Open questions" or any other pointer to that section.
- Do not describe corrections or removals inside the sections; removed items go only under
  "## Open questions".

{profile}
"""


def clean_profile(text):
    """Keep only the profile: drop any chatter before the title and any sign-off line.

    Returns (profile, dropped_preamble). The prompts already ask for this; this is the backstop.
    """
    lines = text.strip().splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    if start is None:
        raise RuntimeError("no '# ' title found in the output")
    preamble = " ".join(l.strip() for l in lines[:start] if l.strip() and l.strip() != "---")
    body = [l for l in lines[start:] if not re.match(r"^\W*(Verified|Compiled)\b.*\d{4}", l.strip())]
    profile = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()
    # Drop bold labels such as "**Conflict flag (firm size).**"; the sentence after them stays.
    profile = re.sub(r"\*\*[^*\n]*\b(conflict|flag)\b[^*\n]*\*\*[ \t]*", "", profile, flags=re.I)
    profile = re.sub(r"[\u26a0\ufe0f]+ ?", "", profile)  # warning signs
    return profile, preamble


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def log(msg):
    print(msg, flush=True)


def ask_claude(prompt, max_turns, label):
    """Run one headless Claude Code pass and print what it does as it goes."""
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--model", "opus", "--allowedTools", "WebSearch,WebFetch",
           "--max-turns", str(max_turns)]
    start = time.time()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    killer = threading.Timer(PASS_TIMEOUT, proc.kill)
    killer.start()
    result, stray, step = None, [], 0

    def stamp():
        mins, secs = divmod(int(time.time() - start), 60)
        return f"    [{label} {mins:02d}:{secs:02d}]"

    try:
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                stray.append(line)  # not JSON: usually an error message from the CLI
                continue
            kind = event.get("type")
            if kind == "system" and event.get("subtype") == "init":
                log(f"{stamp()} started, model {event.get('model', 'unknown')}")
            elif kind == "assistant":
                for block in event.get("message", {}).get("content") or []:
                    if block.get("type") != "tool_use":
                        continue
                    step += 1
                    args = block.get("input") or {}
                    what = args.get("query") or args.get("url") or ""
                    verb = {"WebSearch": "search", "WebFetch": "fetch"}.get(
                        block.get("name"), block.get("name"))
                    log(f"{stamp()} step {step}: {verb} {what}"[:240])
            elif kind == "result":
                result = event
    finally:
        killer.cancel()
        proc.wait()

    if result is None:
        if time.time() - start >= PASS_TIMEOUT:
            raise RuntimeError(f"{label} pass timed out after {PASS_TIMEOUT // 60} minutes")
        raise RuntimeError(("\n".join(stray[-5:]) or f"claude exited with code {proc.returncode}")[:500])
    text = (result.get("result") or "").strip()
    if result.get("is_error") or result.get("subtype") != "success" or not text:
        reason = text or result.get("subtype") or "no output"
        raise RuntimeError(f"{label} pass failed: {reason}"[:500])
    cost = result.get("total_cost_usd")
    log(f"{stamp()} done: {result.get('num_turns', '?')} turns, {step} web calls"
        + (f", ${cost:.2f} at API prices" if isinstance(cost, (int, float)) else ""))
    return text


def log_failure(name, msg):
    with FAILURES.open("a") as f:
        f.write(f"- {date.today()} **{name}**: {msg}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3, help="funds per run")
    ap.add_argument("--max-turns", type=int, default=40, help="agent steps per pass")
    args = ap.parse_args()

    PROFILES.mkdir(exist_ok=True)
    STATUS.mkdir(exist_ok=True)
    FAILURES.touch()
    state = json.loads(LAST_RESEARCHED.read_text()) if LAST_RESEARCHED.exists() else {}

    targets = [t.strip() for t in FUNDS.read_text().splitlines()
               if t.strip() and not t.startswith("#")]
    # Stalest first: never-researched funds, then the oldest last run.
    targets.sort(key=lambda t: state.get(slug(t), 0))

    saved = 0
    batch = targets[:args.limit]
    log(f"This run: {', '.join(batch)}")
    for i, name in enumerate(batch, 1):
        path = PROFILES / f"{slug(name)}.md"
        existing = path.read_text() if path.exists() else ""
        log(f"\n[{i}/{len(batch)}] {name}: {'updating existing profile' if existing else 'new profile'}")
        try:
            draft = ask_claude(RESEARCH_PROMPT.format(name=name, existing=existing),
                               args.max_turns, "research")
            draft, _ = clean_profile(draft)
            final = ask_claude(VERIFY_PROMPT.format(name=name, profile=draft),
                               args.max_turns, "fact-check")
            final, note = clean_profile(final)
            if note:  # the fact-checker's remarks belong in the run log, not the profile
                log(f"  fact-check note: {note[:600]}")
            path.write_text(final + "\n")
            state[slug(name)] = time.time()
            LAST_RESEARCHED.write_text(json.dumps(state, indent=2))
            saved += 1
            log(f"  saved {path.name} ({len(final.split())} words)")
        except Exception as e:
            msg = str(e)
            log_failure(name, msg[:300])
            log(f"  failed: {msg[:200]}")
            if "limit" in msg.lower():
                log("Usage limit reached; stopping until the next run.")
                break

    log(f"\nRun finished: {saved} of {len(batch)} profiles saved.")
    if not saved:
        sys.exit("No profiles saved this run; see the errors above.")


if __name__ == "__main__":
    main()
