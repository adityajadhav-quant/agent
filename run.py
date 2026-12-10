#!/usr/bin/env python3
"""Tiger cub research, quote-first.

Why it is built this way: these briefs shape how a reader understands an investor. A sentence
the investor never said, or a real sentence bent out of its context, teaches the wrong lesson.
So the investors speak in their own words, code checks every word, and a reviewer checks
that each quote keeps the meaning it had where it was said.

Each fund goes through these stages, and progress is saved after each one:

0. People. Opus lists the fund's investment leaders: founders, CIOs, co-CIOs, deputy CIOs and
   lead portfolio managers, current and recent. Investment roles only: no operations,
   finance, legal, investor-relations or marketing people.
1. Collect. Opus searches for sources where each of those people speaks in their own words.
   This script downloads each page and saves its full text. A second search goes wider when
   little is found, deeper when a lot is, and targets anyone with few sources.
2. Extract. Opus reads every saved source in full and copies out what those people said,
   plus the facts each source states. Code keeps only quotes and fact passages that appear
   word for word in the saved text, attaches the paragraph around each quote, drops quotes
   from anyone not on the list, and merges near-duplicates (own words over others', the
   fullest version, then the newest).
3. Assemble. Fable writes the brief from the checked quotes only, giving every investment
   leader the same depth as the founder. Code checks every quote in the brief again.
4. Review. Opus reads each quote in the brief beside the paragraph it came from and flags any
   used in a sense it did not have, or given to the wrong speaker. Flagged passages go.

Outputs: briefs/<fund>.md (the brief) and profiles/<fund>.md (every checked quote and fact
with its source). Each run uploads the source texts as an artifact.

Nothing paid for is lost when a run is cut short. Progress for the fund in hand is saved to
status/work/ (and committed) after the people list, after collecting, after each source is
read, and after the brief is written; the source texts sit beside it until the fund is
finished. The next run resumes exactly there. A run cut short by the usage limit ends with a
red cross, after the results are committed.

The job is finite. A fund is finished once its brief is saved; a fund that errors twice is
listed in status/failures.md and skipped. When none are left, status/complete.txt is written
and later runs do nothing. To research again, delete status/progress.json and status/complete.txt.
"""
import argparse, hashlib, io, json, re, shutil, subprocess, sys, threading, time, unicodedata
import urllib.request
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).parent
FUNDS = ROOT / "funds.txt"                 # the funds to research, one per line
SOURCES = ROOT / "sources"                 # full source texts (not committed)
PROFILES = ROOT / "profiles"               # every checked quote and fact, per fund
BRIEFS = ROOT / "briefs"                   # one readable brief per fund
STATUS = ROOT / "status"
WORK = STATUS / "work"                     # progress and source texts of the fund in hand
PROGRESS = STATUS / "progress.json"        # per-fund state for this pass
FAILURES = STATUS / "failures.md"          # funds that failed and need a look
COMPLETE = STATUS / "complete.txt"         # present once every fund is finished

RESEARCH_MODEL = "opus"     # people, collect, extract, review
WRITER_MODEL = "fable"      # assemble; falls back to Opus if Fable is unavailable
PASS_TIMEOUT = 1800         # seconds allowed for one Claude call
MAX_ATTEMPTS = 2            # errors allowed per fund before it is given up on
CHUNK_TRIES = 2             # tries per source chunk before it is counted as failed
MIN_SOURCE_WORDS = 300      # pages shorter than this are paywalls, stubs or errors
THIN_SOURCES = 8            # fewer readable sources than this after round 1: search wider
MAX_SOURCES = 40            # cap on saved sources per fund
PER_PERSON = 3              # people with fewer sources than this get a targeted search
MIN_QUOTES = 5              # people with fewer checked quotes than this get one more search
FIX_MAX_WORDS = 4000        # briefs longer than this are not rewritten to fix quote rules:
                            # the rewrite runs out of output and loses the brief, so the
                            # offending lines are removed instead
FIX_MIN_KEPT = 0.8          # a fix that comes back with less than this share of the words
                            # has lost the brief rather than corrected it, and is discarded
CHUNK_CHARS = 40000         # source text sent to the extractor per call
CONTEXT_CHARS = 700         # characters kept on each side of a quote as its context
SECTIONS = ["tiger", "background", "philosophy", "process", "lessons", "influences", "firm"]
SECTION_TITLES = {
    "tiger": "Tiger years", "background": "Background", "philosophy": "How they think",
    "process": "How they analyse a company", "lessons": "Mistakes and lessons",
    "influences": "People and books", "firm": "The firm",
}
# Lower is better: their own words in full beat a journalist's selection.
KIND_RANK = {"transcript": 0, "letter": 0, "talk": 0, "interview": 1, "firm": 2,
             "filing": 2, "article": 3}

WHY = """Why this matters: readers learn how these investors think from this file. A sentence they
never said, or a real sentence taken out of its context, teaches the wrong lesson and can shape
how someone invests. When unsure, leave it out."""

PEOPLE_PROMPT = """List the people on the investment side of the hedge fund {name}, everyone whose
investing views a reader would want to learn:
- the founder or founders;
- the CEO, if the CEO is an investor;
- the current CIO, co-CIOs, deputy CIO, and senior portfolio managers;
- former co-CIOs, CIOs and senior portfolio managers who shaped how the firm invests, including
  those who left to start their own funds (for example, at Viking: Dan Sundheim, who left to
  found D1, and Ning Jin, who left to found Avantyr);
- analysts only if they have spoken publicly about how they invest.

Investment roles only. Leave out operations, finance, legal, compliance, investor relations,
marketing, technology and business-development people, however senior (for example a COO,
CFO, general counsel, or a president with no investing role).

Use web search to check current roles.

Output ONLY a JSON array, no other text:
[{{"name": "full name", "role": "role at the firm, with years if known", "current": true,
  "founder": false}}]
"""

_SOURCE_JSON = """Output ONLY a JSON array, no other text:
[{{"url": "...", "title": "...", "kind": "transcript|interview|letter|talk|article|filing|firm",
  "speakers": ["full names of the people above who speak or are profiled in it"],
  "date": "YYYY-MM-DD, YYYY-MM, YYYY or unknown"}}]
"""

COLLECT_PROMPT = """You are finding sources for a research file on the investment leaders of the
hedge fund {name}:

{people}

Find where each of them speaks in their own words, and the best factual sources on their
careers and the firm.

Search for:
- Each person by name, not only the founder. Every person on the list matters equally.
- Interview and podcast transcripts, conference and panel transcripts, university and
  business-school talks, student-magazine interviews (such as Graham & Doddsville), and
  investor letters published in full.
- Their years at Tiger Management, or at the Tiger cub they came from: how they joined, what
  they covered, what they say they learned, why they left.
- Firm facts: the firm's own website, SEC Form ADV, and established financial press.

Rules:
- Prefer pages where the person's words appear in full: transcripts first, then long Q&A
  interviews, then articles that quote them.
- Use search results only; do not fetch pages.
- Skip video pages (YouTube), audio-only pages, social media, and paywalled sites (WSJ, FT,
  Bloomberg, Institutional Investor).
- Return 12 to 25 sources, the best first.

""" + _SOURCE_JSON

MORE_PROMPT = """You are adding sources to a research file on the investment leaders of the hedge
fund {name}:

{people}

{task}

Skip video pages, audio-only pages, social media and paywalled sites. Use search results
only; do not fetch pages. Return up to 20 new sources, none already tried. Output [] if you
find nothing new.

""" + _SOURCE_JSON + """
Already tried:
{tried}
"""

TASK_THIN = """Little has been found so far. Search wider for any place these people speak in
their own words: smaller podcasts and their transcripts or show notes, university and
business-school talks, student publications, alumni magazines, conference transcripts, local
and trade press, and interviews from earlier roles or under former firm names."""

TASK_RICH = """A lot is published on this fund. Search deeper for where these people speak at
length and are not yet covered: full transcripts of long interviews and podcasts, investor
letters published in full, university talks, and anything on their early careers, their Tiger
years, their mistakes, and the people and books that shaped them."""

TASK_GAPS = """These people have few sources so far; search for each of them by name first:
{gaps}"""

TASK_QUOTE_GAPS = """The sources read so far contain few or none of these people's own words:
{gaps}

Search for each of them by name, for places where they speak at length: podcast transcripts
(including transcript sites such as podscripts.co, spoken.md, signalcast.app and similar),
newsletters that publish full transcripts, conference and university talks, student-magazine
interviews, and long Q&A interviews. Pages that only describe them, short news items and
speaker bios do not help. Paywalled sites such as Colossus do not help."""

EXTRACT_PROMPT = """Below is text from one source about the hedge fund {name}.
Source: {title} ({url}); type: {kind}; date: {date}.

""" + WHY + """

The people to quote, and the only ones:
{people}

Copy out two things.

A. QUOTES. Every passage where one of these people speaks in their own words about investing,
   their career, their years at Tiger Management (or the cub they came from), how they analyse
   companies, positions they explain, how their views changed, mistakes and lessons, people
   and books that shaped them, or how the firm invests.
   - Copy the words exactly as they appear in the text: same words, same order, same
     spelling. No ellipses, no fixed grammar, no joined passages, no words added.
   - Keep whole sentences, and enough of the passage to be understood on its own (up to about
     150 words).
   - Only their own words: in a Q&A, the answer, never the question; in an article, only words
     inside quotation marks attributed to them. Leave out the quotation marks.
   - Never quote anyone not on the list, such as interviewers, operations, finance or
     investor-relations staff.

B. FACTS about these people and the firm's investing: dates, roles, career moves, education,
   firm size and performance, and their Tiger story, as this source states them. For each:
   the claim in one short plain sentence, and the exact passage that states it, word for word.

Give each item a section: tiger, background, philosophy, process, lessons, influences, firm.

Output ONLY JSON, no other text:
{{"quotes": [{{"speaker": "full name", "text": "...", "section": "...", "topic": "2 to 6 words"}}],
 "facts": [{{"about": "full name, or the firm", "claim": "...", "evidence": "...", "section": "..."}}]}}
If the text has nothing relevant, output {{"quotes": [], "facts": []}}.

Text:
<<<
{text}
>>>
"""

ASSEMBLE_PROMPT = """You are writing a brief on the investment leaders of {name} for an investor
who wants to learn how they think. Your only material is the checked quotes and facts below,
each with an id.

""" + WHY + """

The people, in the order to write them up:
{people}

Structure:
1. A "# " title naming the fund and its founder.
2. One "## " section per person above who has material, in that order, each headed with their
   name and role. Give every person the same depth as the founder, as far as the material
   allows: a co-CIO, portfolio manager or former co-CIO is as important as the founder, and a
   brief that covers only the founder has failed. For someone who left to start their own
   fund, cover their years here and their views in full, and say where they went. Within each
   person, use these "### "
   subsections, skipping any with nothing to say:
   - Background and path: early life, education, career before the fund, and their own Tiger
     story (how they came to Tiger Management or the cub they came from, what they covered,
     what they say they learned, how and why they left). Write the story properly for this
     person. Do not open with a general account of Julian Robertson or of Tiger cubs; readers
     already know it.
   - How they think.
   - How they analyse a company: where ideas come from, what they look for, sizing, selling,
     shorting and risk, and positions they have explained.
   - How their views changed, with years.
   - Mistakes and lessons.
   - People and books that shaped them.
3. "## The firm today": size, strategy and performance, with dates.

Nobody outside the list gets a section or a quote. The brief covers the investing side only.

How much to write: there are {n_quotes} checked quotes from {n_sources} sources.
- Where the material is rich, be selective and go deep: choose the quotes that best show how
  each person actually thinks and decides, the specific and revealing over general remarks,
  and build each subsection into a full, connected account.
- Where it is thin, use what there is and keep it short. Never pad or stretch.

How to write it:
- Let them speak. Most of the brief should be their quotes, in double quotation marks, copied
  exactly from the list. You may use part of a quote if it is one unbroken run of its words
  and keeps its meaning. Never join pieces, change a word, or use ellipses.
- Put the id straight after each quote, like "..." [q12], and after each sentence that states
  a fact, like [f4]. The ids are replaced with source links afterwards.
- Your own words are only for two things: the background and Tiger story, where every
  sentence rests on listed facts and ends with their ids; and short linking phrases between
  quotes, such as "On shorting, he said" or "Twenty years later, she put it this way". Add no
  interpretation, opinion or outside knowledge.
- When quotes make the same point, use the best one: their own telling over someone describing
  them, the fullest version, and for views that change, the most recent with its year. If a
  view clearly changed, keep both, each with its year.
- If sources give different figures, state both with their ids; do not pick one.
- Order quotes within a subsection so they read as a line of thought, or in time order. If two
  quotes do not connect without a bridge you would have to invent, start a new paragraph.
- Use each quote at most once. One paragraph or bullet per line.
- Never write about what the material lacks ("that is all the checked material on him", "no
  sources cover this"). If someone has little, write the little there is.
- When a quote is part of your sentence, end it cleanly: no stray comma before the closing
  quotation mark.
- Before you finish, read the brief from the top as a new reader would and fix the order,
  repeats and jumps in time.
- Output ONLY the Markdown brief.

Quotes:
{quotes}

Facts:
{facts}
"""

FIX_PROMPT = """Your brief on {name} below breaks these rules:

{problems}

Fix only these points and output ONLY the corrected Markdown brief. Every quote must be an
unbroken run of words from the quote whose id follows it, and every sentence in your own
words must end with the ids of the facts it rests on.

Quotes:
{quotes}

Facts:
{facts}

Brief:
{brief}
"""

REVIEW_PROMPT = """You are an independent reviewer of a brief on the investment leaders of {name}.

""" + WHY + """

For each quote used in the brief, you get the quote and the passage around it in the original
source. Check, quote by quote:
1. Is the speaker right? The words must be said by the person the brief gives them to, not by
   an interviewer or someone they were quoting.
2. Does the brief use the quote in the sense it has in its passage? Flag it if the brief's
   framing, linking phrase or placement makes it mean something different, for example a view
   they were describing and rejecting, a joke taken as literal, a past view presented as
   current, or a remark about one company presented as a general rule.

Flag only real problems, not style. Output ONLY JSON, no other text:
{{"flagged": [{{"id": "q12", "reason": "one short sentence"}}]}}
Output {{"flagged": []}} if every quote is used faithfully.

Brief:
{brief}

Quotes used, with their passages:
{used}
"""


# ---------------------------------------------------------------- helpers

def log(msg):
    print(msg, flush=True)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


_PUNCT = str.maketrans({"‘": "'", "’": "'", "‛": "'", "′": "'",
                        "“": '"', "”": '"', "„": '"', "«": '"',
                        "»": '"', "–": "-", "—": "-", "−": "-",
                        " ": " ", "…": "..."})


def flat(text):
    """Text with typography unified and whitespace collapsed, case kept."""
    text = unicodedata.normalize("NFKC", text).translate(_PUNCT).replace('"', "")
    return re.sub(r"\s+", " ", text).strip()


def norm(text):
    """Text for word-for-word matching: same words, ignoring typography and case."""
    return flat(text).lower()


def core(text):
    """The part of a quote that must be found: without outer punctuation."""
    return norm(text).strip(" .,;:!?-'")


def parse_json(text, opener):
    """The first JSON value of the expected shape in the output, ignoring any text around it."""
    want = list if opener == "[" else dict
    decoder = json.JSONDecoder()
    i = text.find(opener)
    while i >= 0:
        try:
            obj, _ = decoder.raw_decode(text, i)
            if isinstance(obj, want) and (want is dict or not obj or isinstance(obj[0], dict)):
                return obj
        except ValueError:
            pass
        i = text.find(opener, i + 1)
    raise ValueError("no JSON of the expected shape in the output")


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))


class UsageLimit(Exception):
    pass


def ask_claude(prompt, label, model, max_turns, tools=None, fallback=None):
    """Run one headless Claude Code call; on failure, try the fallback model once."""
    try:
        return _ask(prompt, label, model, max_turns, tools)
    except UsageLimit:
        raise
    except Exception as e:
        if not fallback:
            raise
        log(f"    [{label}] {model} failed ({str(e)[:120]}); retrying with {fallback}")
        return _ask(prompt, label, fallback, max_turns, tools)


def _ask(prompt, label, model, max_turns, tools):
    cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose",
           "--model", model, "--max-turns", str(max_turns)]
    if tools:
        cmd += ["--allowedTools", tools]
    start = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    proc.stdin.write(prompt)   # prompts with whole sources are too long for the command line
    proc.stdin.close()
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
                stray.append(line)
                continue
            kind = event.get("type")
            if kind == "assistant":
                for block in event.get("message", {}).get("content") or []:
                    if block.get("type") == "tool_use":
                        step += 1
                        args = block.get("input") or {}
                        log(f"{stamp()} step {step}: {block.get('name')} "
                            f"{args.get('query') or args.get('url') or ''}"[:240])
            elif kind == "result":
                result = event
    finally:
        killer.cancel()
        proc.wait()

    if result is None:
        tail = " ".join(stray[-5:]).lower()
        if "limit" in tail and any(w in tail for w in ("session", "usage", "resets", "rate")):
            raise UsageLimit(" ".join(stray[-5:])[:300])
        if time.time() - start >= PASS_TIMEOUT:
            raise RuntimeError(f"{label} timed out after {PASS_TIMEOUT // 60} minutes")
        raise RuntimeError(("\n".join(stray[-5:]) or f"claude exited with {proc.returncode}")[:500])
    text = (result.get("result") or "").strip()
    if result.get("is_error") or result.get("subtype") != "success" or not text:
        reason = text or result.get("subtype") or "no output"
        if "limit" in reason.lower():
            raise UsageLimit(reason[:300])
        raise RuntimeError(f"{label} failed: {reason}"[:500])
    cost = result.get("total_cost_usd")
    log(f"{stamp()} done with {model}: {result.get('num_turns', '?')} turns"
        + (f", ${cost:.2f} at API prices" if isinstance(cost, (int, float)) else ""))
    return text


# ---------------------------------------------------------------- stage 0: people

def find_people(name):
    people = parse_json(ask_claude(PEOPLE_PROMPT.format(name=name), "people",
                                   RESEARCH_MODEL, 15, tools="WebSearch"), "[")
    people = [p for p in people if (p.get("name") or "").strip()]
    if not people:
        raise RuntimeError("could not identify the fund's investment leaders")
    # Founders first, then current leaders, then former ones.
    people.sort(key=lambda p: (not p.get("founder"), not p.get("current")))
    log("  people: " + "; ".join(f"{p['name']} ({p.get('role', '')})" for p in people))
    return people


def people_list(people):
    return "\n".join(f"- {p['name']}: {p.get('role', '')}"
                     + ("" if p.get("current", True) else " (former)") for p in people)


def person_of(speaker, people):
    """The listed person a speaker name refers to, matched on surname and given name."""
    s = norm(speaker or "")
    for p in people:
        parts = norm(p["name"]).replace(".", "").split()
        if parts and parts[-1] in s.split() and (len(parts) == 1 or parts[0][:3] in s):
            return p["name"]
    return None


# ---------------------------------------------------------------- stage 1: collect

BROWSER_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
BOT_UA = "tiger-research/1.0 (https://github.com/adityajadhav-quant/agent)"


def _get(url, ua=BROWSER_UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read(20_000_000), resp.headers.get("Content-Type", "")


def _main_text(data, ctype, url):
    if "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    import trafilatura
    return trafilatura.extract(data.decode("utf-8", errors="replace"), include_comments=False,
                               include_tables=True, favor_recall=True) or ""


def _other_routes(url):
    """Other addresses that serve the same text, for sites that block servers."""
    from urllib.parse import urlparse, quote
    u = urlparse(url)
    routes = []
    m = re.match(r"/p/([^/?#]+)", u.path)
    if m:                                   # Substack (incl. custom domains): the posts API
        routes.append(("substack", f"{u.scheme}://{u.netloc}/api/v1/posts/{m.group(1)}", BOT_UA))
    if u.netloc.endswith("wikipedia.org") and u.path.startswith("/wiki/"):
        title = u.path[len("/wiki/"):]
        routes.append(("html", f"{u.scheme}://{u.netloc}/api/rest_v1/page/html/{title}", BOT_UA))
    routes.append(("html", f"https://web.archive.org/web/2026id_/{quote(url, safe=':/?=&%')}", BOT_UA))
    return routes


def page_text(url):
    """Download a page or PDF and return its main text ('' if it cannot be read).

    If the site blocks the download or returns too little (a block page), try other routes
    to the same text: the Substack posts API, the Wikipedia API, then the Internet Archive.
    """
    best, error = "", None
    try:
        best = _main_text(*_get(url), url)
    except Exception as e:
        error = e
    if len(best.split()) >= MIN_SOURCE_WORDS:
        return best
    for kind, alt, ua in _other_routes(url):
        try:
            data, ctype = _get(alt, ua)
            if kind == "substack":
                post = json.loads(data)
                data, ctype = (post.get("body_html") or "").encode(), "text/html"
            text = _main_text(data, ctype, url)
        except Exception:
            continue
        if len(text.split()) > len(best.split()):
            best = text
        if len(best.split()) >= MIN_SOURCE_WORDS:
            log(f"    read {url[:80]} via {alt.split('/')[2]}")
            return best
    if not best and error:
        raise error
    return best


def collect(name, people, folder):
    """Find sources and save their full text. Returns the list of saved sources."""
    folder.mkdir(parents=True, exist_ok=True)
    saved, seen = [], set()
    plist = people_list(people)
    found = parse_json(ask_claude(COLLECT_PROMPT.format(name=name, people=plist), "collect",
                                  RESEARCH_MODEL, 40, tools="WebSearch"), "[")
    _save_sources(found, folder, saved, seen)

    counts = {p["name"]: 0 for p in people}
    for s in saved:
        for sp in s.get("speakers") or []:
            who = person_of(sp, people)
            if who:
                counts[who] += 1
    gaps = [n for n, c in counts.items() if c < PER_PERSON]
    thin = len(saved) < THIN_SOURCES
    task = TASK_THIN if thin else TASK_RICH
    if gaps:
        task = TASK_GAPS.format(gaps="\n".join(f"- {g}" for g in gaps)) + "\n\n" + task
    log(f"    round 1: {len(saved)} readable sources ({'thin' if thin else 'well covered'})"
        + (f"; few sources for {', '.join(gaps)}" if gaps else ""))
    search_more(name, people, folder, saved, seen, task, "collect 2")
    return saved, seen


def search_more(name, people, folder, saved, seen, task, label):
    """One more search round. Returns the sources it added."""
    before = len(saved)
    try:
        found = parse_json(ask_claude(
            MORE_PROMPT.format(name=name, people=people_list(people), task=task,
                               tried="\n".join(sorted(seen)) or "(none)"),
            label, RESEARCH_MODEL, 40, tools="WebSearch"), "[")
        _save_sources(found, folder, saved, seen)
    except UsageLimit:
        raise
    except Exception as e:
        log(f"    {label} skipped: {str(e)[:120]}")
    save_json(folder / "index.json", saved)
    return saved[before:]


def _save_sources(found, folder, saved, seen):
    for item in found:
        if len(saved) >= MAX_SOURCES:
            return
        url = (item.get("url") or "").strip()
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        try:
            text = page_text(url)
        except Exception as e:
            log(f"    skip {url[:100]}: {str(e)[:80]}")
            continue
        words = len(text.split())
        digest = hashlib.sha1(norm(text).encode()).hexdigest()
        if words < MIN_SOURCE_WORDS:
            log(f"    skip {url[:100]}: only {words} words (paywall or empty page)")
            continue
        if digest in {s["hash"] for s in saved}:
            log(f"    skip {url[:100]}: same text as a saved source")
            continue
        sid = f"s{len(saved) + 1:02d}"
        (folder / f"{sid}.txt").write_text(text)
        saved.append({"id": sid, "url": url, "title": (item.get("title") or url).strip(),
                      "kind": item.get("kind") or "article", "date": item.get("date") or "unknown",
                      "speakers": item.get("speakers") or [], "words": words, "hash": digest})
        log(f"    saved {sid}: {words} words, {url[:100]}")


# ---------------------------------------------------------------- stage 2: extract

def chunks(text):
    step = CHUNK_CHARS - 1000           # overlap so a passage on a boundary is not lost
    return [text[i:i + CHUNK_CHARS] for i in range(0, max(len(text), 1), step)]


def context_of(snippet, flat_text, lower_text):
    """The passage around a quote in its source, or None if the quote is not there."""
    c = core(snippet)
    i = lower_text.find(c) if c else -1
    if i < 0:
        return None
    a, b = max(0, i - CONTEXT_CHARS), min(len(flat_text), i + len(c) + CONTEXT_CHARS)
    return ("..." if a else "") + flat_text[a:b] + ("..." if b < len(flat_text) else "")


def extract(name, people, folder, work, save):
    """Read every source not yet read; keep only quotes and facts found word for word.

    Adds to work["quotes"] and work["facts"], and calls save() after each source, so a run cut
    short resumes at the next unread source.
    """
    plist = people_list(people)
    dropped, done = work["dropped"], work["read"]
    for src in work["sources"]:
        if src["id"] in done:
            continue
        text = (folder / f"{src['id']}.txt").read_text()
        flat_text = flat(text)
        lower_text = flat_text.lower()
        if len(lower_text) != len(flat_text):      # rare characters change length when lowered
            lower_text = norm(text)
            flat_text = lower_text
        for n, part in enumerate(chunks(text), 1):
            out = None
            for attempt in range(1, CHUNK_TRIES + 1):
                try:
                    out = parse_json(ask_claude(
                        EXTRACT_PROMPT.format(name=name, title=src["title"], url=src["url"],
                                              kind=src["kind"], date=src["date"], people=plist,
                                              text=part),
                        f"extract {src['id']}.{n}", RESEARCH_MODEL, 3), "{")
                    break
                except UsageLimit:
                    raise
                except Exception as e:
                    log(f"    extract {src['id']}.{n} try {attempt} failed: {str(e)[:120]}")
            if out is None:
                dropped["chunks that could not be read"] = dropped.get("chunks that could not be read", 0) + 1
                continue
            for q in out.get("quotes") or []:
                who = person_of(q.get("speaker"), people)
                ctx = context_of(q.get("text", ""), flat_text, lower_text)
                if not who:
                    dropped["not an investment leader"] += 1
                elif ctx is None or len(core(q["text"]).split()) < 6:
                    dropped["not word for word"] += 1
                else:
                    sec = q.get("section") if q.get("section") in SECTIONS else "philosophy"
                    work["quotes"].append({"speaker": who, "text": q["text"].strip(), "section": sec,
                                           "topic": q.get("topic", ""), "source": src["id"],
                                           "context": ctx})
            for f in out.get("facts") or []:
                ev = f.get("evidence", "")
                if (f.get("claim") and len(core(ev).split()) >= 4
                        and context_of(ev, flat_text, lower_text) is not None):
                    sec = f.get("section") if f.get("section") in SECTIONS else "firm"
                    work["facts"].append({"about": f.get("about", ""), "claim": f["claim"].strip(),
                                          "evidence": ev.strip(), "section": sec, "source": src["id"]})
                else:
                    dropped["not word for word"] += 1
        done.append(src["id"])
        save()


def quotes_per_person(people, quotes):
    return {p["name"]: sum(q["speaker"] == p["name"] for q in quotes) for p in people}


def finalize(people, quotes, facts, sources, dropped):
    """Merge near-duplicates and number everything."""
    by_id = {s["id"]: s for s in sources}
    quotes = dedupe_quotes(quotes, by_id)
    facts = dedupe_facts(facts)
    for i, q in enumerate(quotes, 1):
        q["id"] = f"q{i}"
    for i, f in enumerate(facts, 1):
        f["id"] = f"f{i}"
    log(f"  checked: {len(quotes)} quotes and {len(facts)} facts kept; dropped "
        + ", ".join(f"{v} {k}" for k, v in dropped.items()))
    log("  quotes per person: " + "; ".join(
        f"{k} {v}" for k, v in quotes_per_person(people, quotes).items()))
    return quotes, facts


def _better(a, b, by_id):
    """The quote to keep of two near-duplicates."""
    def key(q):
        src = by_id[q["source"]]
        return (KIND_RANK.get(src["kind"], 3), -len(core(q["text"])), _neg_date(src["date"]))
    return a if key(a) <= key(b) else b


def _neg_date(d):
    digits = re.sub(r"\D", "", d or "")[:8].ljust(8, "0")
    return -int(digits) if digits.strip("0") else 0


def dedupe_quotes(quotes, by_id):
    kept = []
    for q in quotes:
        cq = core(q["text"])
        for i, k in enumerate(kept):
            if k["speaker"] != q["speaker"]:
                continue
            ck = core(k["text"])
            same = cq in ck or ck in cq
            if not same:
                m = SequenceMatcher(None, cq, ck, autojunk=False)
                same = m.quick_ratio() > 0.8 and m.ratio() > 0.8
            if same:
                kept[i] = _better(q, k, by_id)
                break
        else:
            kept.append(q)
    return kept


def dedupe_facts(facts):
    kept, seen = [], set()
    for f in facts:
        key = (f["source"], core(f["evidence"]))
        if key not in seen:
            seen.add(key)
            kept.append(f)
    return kept


# ---------------------------------------------------------------- stage 3: assemble

def material(quotes, facts, by_id):
    q_lines = [f"[{q['id']}] {q['speaker']} ({by_id[q['source']]['date']}, "
               f"{by_id[q['source']]['kind']}; {q['section']}, {q.get('topic', '')}): \"{q['text']}\""
               for q in quotes]
    f_lines = [f"[{f['id']}] {f['claim']} (about {f.get('about') or 'the firm'}; source date "
               f"{by_id[f['source']]['date']}; passage: \"{f['evidence']}\")" for f in facts]
    return "\n".join(q_lines), "\n".join(f_lines)


QUOTE_RE = re.compile(r'[“"]([^“”"\n]+)[”"]\s*\[((?:[qf]\d+)(?:\s*[,;]\s*[qf]\d+)*)\]')
LOOSE_QUOTE_RE = re.compile(r'[“"]([^“”"\n]+)[”"]')
ID_RE = re.compile(r"\s*\[((?:[qf]\d+)(?:\s*[,;]\s*[qf]\d+)*)\]")


def ids_in(line):
    return [i for g in ID_RE.findall(line) for i in re.split(r"\s*[,;]\s*", g)]


def problems(brief, quotes, facts):
    """Every way the brief breaks the quote rules, as (line number, message)."""
    qtext = {q["id"]: norm(q["text"]) for q in quotes}
    known = set(qtext) | {f["id"] for f in facts}
    found, used = [], set()
    for n, line in enumerate(brief.splitlines()):
        if not line.strip():
            continue
        for i in ids_in(line):
            if i not in known:
                found.append((n, f"unknown id [{i}]"))
        attributed = set()
        for m in QUOTE_RE.finditer(line):
            attributed.add(m.start())
            ids = re.split(r"\s*[,;]\s*", m.group(2))
            if not any(i in qtext and core(m.group(1)) in qtext[i] for i in ids):
                found.append((n, f'quote not found word for word in [{", ".join(ids)}]: "{m.group(1)[:80]}"'))
            for i in ids:
                if i in qtext and i in used:
                    found.append((n, f"[{i}] is used more than once"))
                used.add(i)
        for m in LOOSE_QUOTE_RE.finditer(line):
            if m.start() not in attributed and len(m.group(1).split()) >= 5:
                found.append((n, f'quote without an id: "{m.group(1)[:80]}"'))
        if line.lstrip().startswith("#"):
            continue
        prose = ID_RE.sub("", LOOSE_QUOTE_RE.sub("", line))
        if len(prose.split()) > 30 and not ID_RE.search(line):
            found.append((n, f'own-words passage with no fact ids: "{line.strip()[:80]}"'))
    return found


def remove_lines(brief, numbers):
    return "\n".join(l for n, l in enumerate(brief.splitlines()) if n not in numbers)


def first_heading(text):
    return text[text.find("# "):] if "# " in text else text


def assemble(name, people, quotes, facts, by_id):
    """Write the brief and enforce the quote rules. Returns the brief with ids still in it."""
    q_text, f_text = material(quotes, facts, by_id)
    brief = first_heading(ask_claude(
        ASSEMBLE_PROMPT.format(name=name, people=people_list(people), quotes=q_text,
                               facts=f_text, n_quotes=len(quotes),
                               n_sources=len({q["source"] for q in quotes})),
        "assemble", WRITER_MODEL, 3, fallback=RESEARCH_MODEL))
    found = problems(brief, quotes, facts)
    if found:
        words = len(brief.split())
        if words > FIX_MAX_WORDS:
            # The fix pass re-emits the whole brief. Past a few thousand words it runs out of
            # output and saves a fragment, so the lines are removed below instead.
            log(f"  {len(found)} problems in a {words}-word brief: too long to rewrite safely, "
                f"removing those lines instead")
        else:
            log(f"  {len(found)} problems in the brief; asking for one fix")
            listed = "\n".join(f"- {msg}" for _, msg in found[:60])
            fixed = first_heading(ask_claude(
                FIX_PROMPT.format(name=name, problems=listed, quotes=q_text, facts=f_text,
                                  brief=brief),
                "fix", WRITER_MODEL, 3, fallback=RESEARCH_MODEL))
            if len(fixed.split()) < FIX_MIN_KEPT * words:
                log(f"  the fix came back {len(fixed.split())} words against {words}: keeping "
                    f"the original brief and removing the failing lines instead")
            else:
                brief = fixed
                found = problems(brief, quotes, facts)
    for _, msg in found:
        log(f"  removed: {msg}")
    return remove_lines(brief, {n for n, _ in found}), len(found)


# ---------------------------------------------------------------- stage 4: review

def review(name, brief, quotes):
    """Drop passages whose quotes lose their meaning or speaker out of context."""
    by_q = {q["id"]: q for q in quotes}
    used = [i for i in dict.fromkeys(i for l in brief.splitlines() for i in ids_in(l)) if i in by_q]
    if not used:
        return brief, 0
    listing = "\n\n".join(f"[{i}] {by_q[i]['speaker']}: \"{by_q[i]['text']}\"\n"
                          f"Passage: {by_q[i]['context']}" for i in used)
    try:
        out = parse_json(ask_claude(REVIEW_PROMPT.format(name=name, brief=brief, used=listing),
                                    "review", RESEARCH_MODEL, 3), "{")
    except UsageLimit:
        raise
    except Exception as e:
        # An unreviewed brief is not finished: fail the fund so the next run reviews it again
        # (the brief is saved, so only the review is redone).
        raise RuntimeError(f"review failed: {str(e)[:200]}")
    flagged = {f.get("id"): f.get("reason", "") for f in out.get("flagged") or [] if f.get("id") in by_q}
    lines = brief.splitlines()
    bad = {n for n, l in enumerate(lines) if set(ids_in(l)) & set(flagged)}
    for i, reason in flagged.items():
        log(f"  review removed [{i}]: {reason[:150]}")
    return remove_lines(brief, bad), len(flagged)


# ---------------------------------------------------------------- outputs

def link_sources(brief, quotes, facts, by_id):
    """Replace ids with source links at the end of each paragraph or bullet."""
    src_of = {x["id"]: x["source"] for x in quotes + facts}
    out = []
    for line in brief.splitlines():
        ids = ids_in(line)
        line = ID_RE.sub("", line).rstrip()
        # A quote cut at a comma: '...years ago,".' reads as '...years ago."'
        line = re.sub(r',(["”])([.;:])', r'\2\1', line)
        line = re.sub(r',(["”])(\s*$)', r'.\1\2', line)
        sids = list(dict.fromkeys(src_of[i] for i in ids if i in src_of))
        if sids and not line.lstrip().startswith("#"):
            line += " (" + "; ".join(f"[{_short(by_id[s]['title'])}]({by_id[s]['url']})"
                                     for s in sids) + ")"
        out.append(line)
    return drop_empty_headings(re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()) + "\n"


def drop_empty_headings(text):
    """Remove headings left with nothing under them (after failing passages are removed)."""
    lines = text.splitlines()
    for _ in range(3):                      # repeat so a section left empty by its subsections goes too
        keep = []
        for i, line in enumerate(lines):
            level = len(line) - len(line.lstrip("#"))
            if line.startswith("#") and line[level:level + 1] == " " and level > 1:
                rest = next((l for l in lines[i + 1:] if l.strip()), "")
                nxt = len(rest) - len(rest.lstrip("#"))
                if not rest or (rest.startswith("#") and nxt <= level):
                    continue
            keep.append(line)
        lines = keep
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _short(title):
    title = re.sub(r"[\[\]]", "", title).strip()
    return title if len(title) <= 70 else title[:67].rsplit(" ", 1)[0] + "..."


def write_profile(name, people, quotes, facts, sources):
    """Every checked quote and fact, as found, grouped by person and section."""
    by_id = {s["id"]: s for s in sources}

    def cite(sid):
        s = by_id[sid]
        return f"[{_short(s['title'])}]({s['url']})" + (f", {s['date']}" if s["date"] != "unknown" else "")

    lines = [f"# {name}: quotes and facts", ""]
    for p in people:
        qs = [q for q in quotes if q["speaker"] == p["name"]]
        if not qs:
            continue
        lines += [f"## {p['name']}, {p.get('role', '')}".rstrip(", "), ""]
        for sec in SECTIONS:
            for q in (q for q in qs if q["section"] == sec):
                lines += [f"**{SECTION_TITLES[sec]}**, {cite(q['source'])}", "",
                          f"> {q['text']}", ""]
    if facts:
        lines += ["## Facts", ""]
        for sec in SECTIONS:
            for f in (f for f in facts if f["section"] == sec):
                lines.append(f"- {f['claim']} ({cite(f['source'])})")
        lines.append("")
    lines += ["## Sources", ""]
    lines += [f"{i}. [{_short(s['title'])}]({s['url']}), {s['kind']}, {s['date']}"
              for i, s in enumerate(sources, 1)]
    (PROFILES / f"{slug(name)}.md").write_text("\n".join(lines).strip() + "\n")


def research(name):
    work_file = WORK / f"{slug(name)}.json"
    folder = WORK / slug(name)              # source texts, committed until the fund is finished
    work = json.loads(work_file.read_text()) if work_file.exists() else {}

    def save(**changes):
        work.update(changes)
        save_json(work_file, work)

    if work.get("stage") in ("collected", "reading") and not all(
            (folder / f"{s['id']}.txt").exists() for s in work["sources"]):
        log("  saved source texts are missing; collecting again")
        work = {"stage": "people", "people": work["people"]}

    if work.get("stage") != "extracted":
        if not work.get("people"):
            log("  stage 0: people")
            save(stage="people", people=find_people(name))
        people = work["people"]
        if work["stage"] == "people":
            log("  stage 1: collect")
            shutil.rmtree(folder, ignore_errors=True)
            sources, seen = collect(name, people, folder)
            if not sources:
                raise RuntimeError("no readable sources found")
            save(stage="collected", sources=sources, seen=sorted(seen), read=[], quotes=[],
                 facts=[], dropped={"not word for word": 0, "not an investment leader": 0},
                 gaps_searched=False)
        else:
            log(f"  resuming: {len(work['read'])} of {len(work['sources'])} sources already read")
        save(stage="reading")
        log(f"  stage 2: extract from {len(work['sources'])} sources")
        extract(name, people, folder, work, save)
        if not work["gaps_searched"]:
            # Anyone still with few of their own words gets one targeted search.
            per = quotes_per_person(people, work["quotes"])
            gaps = [p["name"] for p in people if per[p["name"]] < MIN_QUOTES]
            if gaps:
                log(f"  few quotes from {', '.join(gaps)}; searching for them by name")
                seen = set(work["seen"])
                new = search_more(name, people, folder, work["sources"], seen,
                                  TASK_QUOTE_GAPS.format(gaps="\n".join(f"- {g}" for g in gaps)),
                                  "collect 3")
                save(seen=sorted(seen), gaps_searched=True)
                if new:
                    log(f"  extract from {len(new)} more sources")
                    extract(name, people, folder, work, save)
            else:
                save(gaps_searched=True)
        quotes, facts = finalize(people, work["quotes"], work["facts"], work["sources"], work["dropped"])
        if not quotes and not facts:
            raise RuntimeError("nothing in the sources could be checked word for word")
        sources = [{k: v for k, v in s.items() if k != "hash"} for s in work["sources"]]
        failed_chunks = work["dropped"].get("chunks that could not be read", 0)
        work = {"stage": "extracted", "people": people, "sources": sources,
                "quotes": quotes, "facts": facts, "failed_chunks": failed_chunks}
        save()
        # The texts go to this run's artifact; they are no longer needed in git.
        SOURCES.mkdir(exist_ok=True)
        shutil.rmtree(SOURCES / slug(name), ignore_errors=True)
        if folder.exists():
            shutil.move(str(folder), str(SOURCES / slug(name)))
    else:
        log("  resuming from saved checked quotes")
    people, sources, quotes, facts = work["people"], work["sources"], work["quotes"], work["facts"]

    write_profile(name, people, quotes, facts, sources)
    by_id = {s["id"]: s for s in sources}
    if "brief" in work:
        log("  resuming from the saved brief")
        brief, removed = work["brief"], work["removed"]
    else:
        log("  stage 3: assemble")
        brief, removed = assemble(name, people, quotes, facts, by_id)
        save(brief=brief, removed=removed)
    log("  stage 4: review")
    brief, flagged = review(name, brief, quotes)
    brief = link_sources(brief, quotes, facts, by_id)
    (BRIEFS / f"{slug(name)}.md").write_text(brief)
    work_file.unlink(missing_ok=True)
    shutil.rmtree(folder, ignore_errors=True)
    log(f"  saved briefs/{slug(name)}.md ({len(brief.split())} words); "
        f"{removed} passages removed by the quote check, {flagged} by the review")
    return {"people": len(people), "sources": len(sources), "quotes": len(quotes),
            "facts": len(facts), "removed_by_check": removed, "removed_by_review": flagged,
            "chunks_not_read": work.get("failed_chunks", 0)}


def log_failure(name, msg):
    with FAILURES.open("a") as f:
        f.write(f"- {date.today()} **{name}**: {msg}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3, help="funds per run")
    ap.add_argument("--budget-minutes", type=int, default=150,
                    help="start no new fund after this many minutes")
    ap.add_argument("--fund", help="research this one fund now (for testing)")
    args = ap.parse_args()

    for d in (SOURCES, PROFILES, BRIEFS, STATUS):
        d.mkdir(exist_ok=True)
    FAILURES.touch()
    if COMPLETE.exists() and not args.fund:
        log("Every fund is finished (status/complete.txt); nothing to do.")
        return
    progress = json.loads(PROGRESS.read_text()) if PROGRESS.exists() else {}
    targets = [t.strip() for t in FUNDS.read_text().splitlines()
               if t.strip() and not t.startswith("#")]

    def todo():
        return [t for t in targets if progress.get(slug(t), {}).get("state") not in ("done", "failed")]

    def finish():
        COMPLETE.write_text(f"All funds finished on {date.today()}.\n")
        log("Every fund is finished. Wrote status/complete.txt; no more runs will start.")

    batch = [args.fund] if args.fund else todo()[:args.limit]
    if not batch:
        return finish()
    log(f"This run: {', '.join(batch)} ({len(todo())} funds left)")

    started, done_now, cut_short = time.time(), 0, False
    for i, name in enumerate(batch, 1):
        if (time.time() - started) / 60 > args.budget_minutes:
            log("Time budget for this run used; the rest wait for the next run.")
            break
        entry = progress.setdefault(slug(name), {"attempts": 0})
        log(f"\n[{i}/{len(batch)}] {name}")
        try:
            entry.update(state="done", finished=date.today().isoformat(), **research(name))
            done_now += 1
        except UsageLimit as e:
            log(f"  usage limit reached ({str(e)[:120]}); stopping until the next run")
            cut_short = True
            break
        except Exception as e:
            entry["attempts"] += 1
            msg = str(e)[:300]
            log(f"  failed (attempt {entry['attempts']} of {MAX_ATTEMPTS}): {msg}")
            if entry["attempts"] >= MAX_ATTEMPTS:
                entry["state"] = "failed"
                log_failure(name, f"given up after {MAX_ATTEMPTS} attempts: {msg}")
        finally:
            save_json(PROGRESS, progress)

    log(f"\nRun finished: {done_now} of {len(batch)} funds done; {len(todo())} left.")
    if not todo() and not args.fund:
        finish()
    if cut_short:
        # Fail the step so the run shows a red cross; the workflow still commits the results.
        print("::error::Stopped early: Claude usage limit reached. Progress is saved; "
              "start the next run after the limit resets.", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
