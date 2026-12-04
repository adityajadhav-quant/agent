"""Draws docs/tiger-family-tree.svg, the family tree shown in the README.

To add a fund or change a name, edit the lists below and run:

    python3 docs/make_family_tree.py docs/tiger-family-tree.svg
"""
import sys
INK, QUIET, EDGE, ACCENT, BAD, GOOD, TINT = "#1f2328", "#59636e", "#8c959f", "#0969da", "#cf222e", "#1a7f37", "#f6f8fa"
out = []
def rect(cx, y, w, h, kind="plain"):
    x = cx - w / 2
    if kind == "good":
        out.append(f'<rect x="{x:g}" y="{y}" width="{w}" height="{h}" rx="8" fill="{GOOD}" fill-opacity="0.12" stroke="{GOOD}" stroke-width="2"/>')
    elif kind == "bad":
        out.append(f'<rect x="{x:g}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{BAD}" stroke-width="2"/>')
    else:
        out.append(f'<rect x="{x:g}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{EDGE}" stroke-width="1.25"/>')
def text(x, y, s, color=INK, bold=False, size=None, anchor="middle"):
    a = f' text-anchor="{anchor}"' if anchor else ""
    b = ' font-weight="600"' if bold else ""
    z = f' font-size="{size}"' if size else ""
    s = s.replace("&", "&amp;")
    out.append(f'<text x="{x}" y="{y}"{a}{z}{b} fill="{color}">{s}</text>')
def box(cx, y, w, h, kind, name, l2, l3, l4=None, l2c=INK, l3c=QUIET):
    rect(cx, y, w, h, kind)
    text(cx, y + 24, name, bold=True, size=13)
    text(cx, y + 40, l2, l2c)
    text(cx, y + 56, l3, l3c)
    if l4: text(cx, y + 72, l4, INK)
def path(d, arrow=False):
    m = ' marker-end="url(#arrow)"' if arrow else ""
    out.append(f'<path d="{d}"{m}/>')

out.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 996" role="img" aria-label="Tiger Management family tree" font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" font-size="11.5">')
out.append('<title>Tiger Management family tree</title>')
out.append('<rect width="760" height="996" fill="#ffffff"/>')
out.append(f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{EDGE}"/></marker></defs>')
text(24, 32, "Tiger alumni still run many of the largest stock-picking funds", bold=True, size=15, anchor=None)
out.append(f'<g fill="none" stroke="{EDGE}" stroke-width="1.25">')
path("M380 100V120"); path("M94 120H666")
for x in (94, 237, 380, 523, 666): path(f"M{x} 120V140", True)
path("M237 228V248"); path("M162 248H462")
for x in (462, 162, 312): path(f"M{x} 248V264", True)
path("M250 76H12V500"); path("M12 372H680")
for x in (80, 200, 320, 440, 560, 680): path(f"M{x} 372V392", True)
path("M12 500H560")
for x in (200, 320, 440, 560): path(f"M{x} 500V520", True)
path("M320 592V628", True)
out.append('</g>')
out.append(f'<rect x="250" y="52" width="260" height="48" rx="8" fill="{ACCENT}" fill-opacity="0.12" stroke="{ACCENT}" stroke-width="2"/>')
text(380, 72, "Julian Robertson", bold=True, size=13); text(380, 90, "Tiger Management", QUIET)
# largest active cubs: founder in grey, current leaders below
for cx, name, founder, a, b in [
    (94, "Lone Pine", "Steve Mandel", "Granat, co-CIO", "Craver, co-CIO"),
    (237, "Viking Global", "Andreas Halvorsen", "Walsh, CIO", "Mankodi, dep. CIO"),
    (380, "Maverick", "Lee Ainslie", "Silver, co-CIO", "Tykocinski, co-CIO"),
    (523, "Coatue", "Philippe Laffont", "Thomas Laffont", "leads privates"),
    (666, "Tiger Global", "Chase Coleman", "Coleman leads", "all investing")]:
    box(cx, 140, 136, 88, "good", name, founder, a, b, l2c=QUIET, l3c=INK)
for cx, name, who, note in [(162, "D1 Capital", "Dan Sundheim", "ex-Viking"), (312, "Avantyr", "Ning Jin", "ex-Viking co-CIO"), (462, "Avala Global", "Divya Nettimi", "ex-Viking PM, 2022")]:
    box(cx, 264, 136, 72, "good", name, who, note)
text(546, 304, "Viking's next generation", QUIET, anchor=None)
text(24, 364, "Other Tiger cubs, still running", QUIET, anchor=None)
for cx, kind, name, who, note in [(80, "good", "Discovery", "Rob Citrone", "macro and EM"), (200, "good", "Steadfast", "Robert Pitts", "equity, ~$10B"),
        (320, "good", "Egerton", "W. Bollinger", "European equity"), (440, "good", "Deerfield", "Arnold Snider", "healthcare"),
        (560, "plain", "Light Street", "Glen Kacher", "tech long/short"), (680, "good", "Pantera", "Dan Morehead", "crypto")]:
    box(cx, 392, 112, 72, kind, name, who, note)
text(24, 492, "Other Tiger cubs, closed or failed", QUIET, anchor=None)
for cx, kind, name, who, note in [(200, "plain", "Blue Ridge", "John Griffin", "closed 2017"), (320, "plain", "Shumway", "Chris Shumway", "family office 2011"),
        (440, "plain", "Matrix", "David Goel", "closed 2024"), (560, "bad", "Archegos", "Bill Hwang", "failed 2021")]:
    box(cx, 520, 112, 72, kind, name, who, note)
box(320, 628, 132, 72, "plain", "Trend Capital", "Ashwin Vasan", "closed 2023")
out.append(f'<rect x="16" y="736" width="728" height="208" rx="8" fill="{TINT}" stroke="{EDGE}" stroke-width="1"/>')
text(32, 758, "Best-known grand-cubs", bold=True, size=13, anchor=None)
for cx, y, name, who, note in [(140, 768, "Anomaly Capital", "Ben Jacobs", "from Viking, 2019"), (380, 768, "Addition", "Lee Fixel", "from Tiger Global, 2020"),
        (620, 768, "SRS Investment Management", "Karthik Sarma", "from Tiger Global, 2007"), (140, 856, "Tybourne Capital", "Eashwar Krishnan", "from Lone Pine, 2012, Asia"),
        (380, 856, "Sylebra Capital", "Jeff Fieler, Daniel Gibson", "from Coatue, 2011"), (620, 856, "Alpha Wave Global", "Rick Gerson", "from Blue Ridge, 2011")]:
    box(cx, y, 216, 72, "plain", name, who, note)
out.append(f'<rect x="24" y="964" width="14" height="14" rx="3" fill="{GOOD}" fill-opacity="0.12" stroke="{GOOD}" stroke-width="2"/>')
text(46, 975, "most successful so far", QUIET, anchor=None)
out.append(f'<rect x="220" y="964" width="14" height="14" rx="3" fill="none" stroke="{BAD}" stroke-width="2"/>')
text(242, 975, "failed", QUIET, anchor=None)
out.append('</svg>')
open(sys.argv[1], "w").write("\n".join(out) + "\n")
