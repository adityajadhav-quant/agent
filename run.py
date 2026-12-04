#!/usr/bin/env python3
"""Tiger cub research loop: each run researches the stalest few funds via Claude Code (headless)."""
import argparse, json, re, subprocess, sys, time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
STATE = ROOT / "state.json"
TARGETS = ROOT / "targets.txt"
NEEDS_HUMAN = ROOT / "needs_human.md"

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
- If sources conflict, keep both and flag the conflict.
- Put anything unverified or paywalled under "## Open questions".
- Output ONLY the Markdown profile, starting with "# {name}". No preamble.
"""

VERIFY_PROMPT = """You are a strict fact checker. Below is a profile of {name}.
For each fact, fetch its cited URL and check that the quote supports the claim.
Remove facts the source does not support, fix wrong numbers, and end with the line "Verified: {today}".
List anything removed or doubtful under "## Open questions".
Output ONLY the corrected Markdown profile.

{profile}
"""


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def ask_claude(prompt, max_turns):
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", "opus",
           "--allowedTools", "WebSearch,WebFetch", "--max-turns", str(max_turns)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip()[:500])
    return json.loads(out.stdout)["result"].strip()


def log_needs_human(name, msg):
    with NEEDS_HUMAN.open("a") as f:
        f.write(f"- {date.today()} **{name}**: {msg}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3, help="funds per run")
    ap.add_argument("--max-turns", type=int, default=40, help="agent steps per pass")
    args = ap.parse_args()

    DATA.mkdir(exist_ok=True)
    NEEDS_HUMAN.touch()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}

    targets = [t.strip() for t in TARGETS.read_text().splitlines()
               if t.strip() and not t.startswith("#")]
    # Stalest first: never-researched funds, then the oldest last run.
    targets.sort(key=lambda t: state.get(slug(t), 0))

    saved = 0
    for name in targets[:args.limit]:
        path = DATA / f"{slug(name)}.md"
        existing = path.read_text() if path.exists() else ""
        print(f"Researching {name} ...", flush=True)
        try:
            draft = ask_claude(RESEARCH_PROMPT.format(name=name, existing=existing), args.max_turns)
            final = ask_claude(VERIFY_PROMPT.format(name=name, profile=draft,
                                                    today=date.today()), args.max_turns)
            path.write_text(final + "\n")
            state[slug(name)] = time.time()
            STATE.write_text(json.dumps(state, indent=2))
            saved += 1
            print(f"  saved {path.name}")
        except Exception as e:
            msg = str(e)
            log_needs_human(name, msg[:300])
            print(f"  failed: {msg[:200]}")
            if "limit" in msg.lower():
                print("Usage limit reached; stopping until the next run.")
                break

    if not saved:
        sys.exit("No profiles saved this run; see the errors above.")


if __name__ == "__main__":
    main()
