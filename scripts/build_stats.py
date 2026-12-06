"""Draws the GitHub stats, top languages and activity graph cards from the GitHub API.
Runs in GitHub Actions (needs GITHUB_TOKEN). Output: assets/generated/*.svg"""
import json, os, urllib.request, datetime
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("USERNAME", "viralala")
OUT = Path(__file__).resolve().parent.parent / "assets" / "generated"
OUT.mkdir(parents=True, exist_ok=True)
BG, LINE, INK, PINK, BLUE, PAPER, TEAL = "#0B1028", "#2A3470", "#1B2350", "#EC8DB5", "#A9C4F5", "#FBF7F2", "#3FC1B0"
MONO = "'JetBrains Mono','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

def gql(query, **vars):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query, "variables": vars}).encode(),
                                 {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data: raise SystemExit(data["errors"])
    return data["data"]

d = gql("""query($u:String!){ user(login:$u){
  followers{totalCount}
  pullRequests{totalCount} issues{totalCount}
  contributionsCollection{ totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
  repositories(first:100, ownerAffiliations:OWNER, isFork:false){ totalCount nodes{ stargazerCount
    languages(first:10, orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } } } } }""", u=USER)["user"]

repos = d["repositories"]["nodes"]
cc = d["contributionsCollection"]
stats = [
    ("Total stars", sum(r["stargazerCount"] for r in repos)),
    ("Commits (last year)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
    ("Pull requests", d["pullRequests"]["totalCount"]),
    ("Issues", d["issues"]["totalCount"]),
    ("Public repos", d["repositories"]["totalCount"]),
    ("Followers", d["followers"]["totalCount"]),
    ("Contributions (last year)", cc["contributionCalendar"]["totalContributions"]),
]

def frame(w, h, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<style>text{{font-family:{MONO}}}.f{{opacity:0;animation:f .5s ease forwards}}@keyframes f{{to{{opacity:1}}}}</style>'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{BG}" stroke="{LINE}"/>'
            f'<text x="24" y="38" font-size="17" font-weight="700" fill="{PINK}">{escape(title)}</text>{body}</svg>')

# stats card
body = ""
for i, (k, v) in enumerate(stats):
    y = 74 + i * 26
    body += (f'<g class="f" style="animation-delay:{i*.12:.2f}s"><rect x="24" y="{y-10}" width="8" height="8" fill="{[PINK,BLUE,TEAL][i%3]}"/>'
             f'<text x="42" y="{y}" font-size="14" fill="{BLUE}">{k}</text>'
             f'<text x="426" y="{y}" text-anchor="end" font-size="15" font-weight="700" fill="{PAPER}">{v:,}</text></g>')
(OUT / "stats.svg").write_text(frame(450, 270, "Viral's GitHub stats", body))

# top languages (by bytes across own repos)
langs = {}
for r in repos:
    for e in r["languages"]["edges"]:
        n = e["node"]["name"]; langs.setdefault(n, [0, e["node"]["color"] or BLUE]); langs[n][0] += e["size"]
top = sorted(langs.items(), key=lambda x: -x[1][0])[:8]
total = sum(v[0] for _, v in top) or 1
body, x = "", 24
for i, (n, (sz, col)) in enumerate(top):
    w = 402 * sz / total
    body += f'<rect x="{x:.1f}" y="58" width="{max(w,1):.1f}" height="10" fill="{col}"/>'; x += w
for i, (n, (sz, col)) in enumerate(top):
    cx, cy = 24 + (i % 2) * 210, 100 + (i // 2) * 28
    body += (f'<g class="f" style="animation-delay:{i*.1:.2f}s"><circle cx="{cx+5}" cy="{cy-5}" r="5" fill="{col}"/>'
             f'<text x="{cx+16}" y="{cy}" font-size="13" fill="{PAPER}">{escape(n)} <tspan fill="{BLUE}">{100*sz/total:.1f}%</tspan></text></g>')
(OUT / "langs.svg").write_text(frame(450, 270, "Most used languages", body))

# activity graph, last 31 days
days = [d_ for w in cc["contributionCalendar"]["weeks"] for d_ in w["contributionDays"]][-31:]
W, H, L, R, T, B = 1000, 300, 50, 20, 60, 50
mx = max(1, max(x["contributionCount"] for x in days))
pts = [(L + i * (W - L - R) / (len(days) - 1), H - B - x["contributionCount"] / mx * (H - T - B)) for i, x in enumerate(days)]
path = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
area = path + f" L{pts[-1][0]:.1f},{H-B} L{pts[0][0]:.1f},{H-B} Z"
body = f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PINK}" stop-opacity=".45"/><stop offset="1" stop-color="{PINK}" stop-opacity="0"/></linearGradient></defs>'
for k in range(5):
    y = T + k * (H - T - B) / 4
    body += f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="{INK}"/><text x="{L-10}" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="{BLUE}">{round(mx*(4-k)/4)}</text>'
body += f'<path d="{area}" fill="url(#g)"/><path d="{path}" fill="none" stroke="{PINK}" stroke-width="3" stroke-linejoin="round" stroke-dasharray="4000" stroke-dashoffset="4000"><animate attributeName="stroke-dashoffset" to="0" dur="2.5s" fill="freeze"/></path>'
for i, ((a, b), x) in enumerate(zip(pts, days)):
    body += f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{PAPER}"><title>{x["date"]}: {x["contributionCount"]}</title></circle>'
    if i % 3 == 0:
        body += f'<text x="{a:.1f}" y="{H-B+22}" text-anchor="middle" font-size="11" fill="{BLUE}">{x["date"][8:]}</text>'
(OUT / "activity.svg").write_text(frame(W, H, "Contributions over the last 31 days", body))
print("ok", stats, [n for n, _ in top])
