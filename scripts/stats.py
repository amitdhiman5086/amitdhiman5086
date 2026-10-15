#!/usr/bin/env python3
"""Draw assets/activity.svg and assets/langs.svg from the GitHub GraphQL API.

Runs daily in .github/workflows/refresh.yml. Locally:

    GITHUB_TOKEN=$(gh auth token) python3 scripts/stats.py

activity.svg  four figures, then the last 53 weeks drawn as a mountain ridge
              in text: one column per week, height from that week's total,
              the same range as the banner on dhimxn.in. It rises once on load.
langs.svg     where the bytes are, across public non-fork repositories.
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgkit  # noqa: E402

LOGIN = os.environ.get("GH_LOGIN", "amitdhiman5086")
TOKEN = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
W = 720
SKIP_LANGS = {"Jupyter Notebook", "Procfile", "Dockerfile", "Shell",
              "Batchfile", "Makefile"}


def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}",
                 "User-Agent": f"{LOGIN}-profile"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        sys.exit(json.dumps(out["errors"], indent=2))
    return out["data"]


CAL = """query($login:String!,$from:DateTime,$to:DateTime){user(login:$login){
  createdAt
  contributionsCollection(from:$from,to:$to){contributionCalendar{
    totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

REPOS = """query($login:String!,$after:String){user(login:$login){
  repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false,
               privacy:PUBLIC){
    totalCount pageInfo{hasNextPage endCursor}
    nodes{languages(first:12,orderBy:{field:SIZE,direction:DESC}){
      edges{size node{name}}}}}}}"""


def calendar():
    """Every day since the account was created, plus the last-year weeks."""
    now = dt.datetime.now(dt.timezone.utc)
    recent = gql(CAL, login=LOGIN)["user"]
    created = dt.datetime.fromisoformat(recent["createdAt"].replace("Z", "+00:00"))
    cal = recent["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]]
             for w in cal["weeks"]]

    days = {}
    start = created
    while start < now:   # the API caps one window at a year
        end = min(start + dt.timedelta(days=365), now)
        c = gql(CAL, login=LOGIN, **{"from": start.isoformat(),
                                     "to": end.isoformat()})
        for w in c["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
        start = end
    for w in weeks:
        days.update(dict(w))
    return cal["totalContributions"], weeks, days


def streaks(days):
    today = dt.date.today()
    ordered = sorted(days.items())
    longest = run = 0
    best_end = None
    prev = None
    for date, n in ordered:
        d = dt.date.fromisoformat(date)
        if n and prev and (d - prev).days == 1 and run:
            run += 1
        elif n:
            run = 1
        else:
            run = 0
        if run > longest:
            longest, best_end = run, d
        prev = d
    # Current: today counts if it has a contribution, but an empty today
    # does not break a streak that ran through yesterday.
    cur = 0
    d = today if days.get(today.isoformat()) else today - dt.timedelta(days=1)
    while days.get(d.isoformat()):
        cur += 1
        d -= dt.timedelta(days=1)
    return cur, longest, best_end


def languages():
    by_bytes, by_repo, after, total = {}, {}, None, 0
    while True:
        r = gql(REPOS, login=LOGIN, after=after)["user"]["repositories"]
        total = r["totalCount"]
        for repo in r["nodes"]:
            edges = [e for e in repo["languages"]["edges"]
                     if e["node"]["name"] not in SKIP_LANGS]
            for e in edges:
                by_bytes[e["node"]["name"]] = by_bytes.get(e["node"]["name"], 0) + e["size"]
            if edges:
                top = edges[0]["node"]["name"]
                by_repo[top] = by_repo.get(top, 0) + 1
        if not r["pageInfo"]["hasNextPage"]:
            break
        after = r["pageInfo"]["endCursor"]
    return by_bytes, by_repo, total


# ---------------------------------------------------------------- drawing

FS = 12
CW = FS * 0.6
LH = 13


def ridge(weeks, top_y, rows=10):
    """The year as a mountain range. Returns svg body and its height.

    Weekly totals are interpolated across every character column, so the
    53 weeks read as one continuous skyline rather than 53 spikes. The
    outline is drawn in slope characters, the mass below it in dots.
    """
    left = 24
    ncol = int((W - 2 * left) / CW)
    totals = [sum(n for _, n in w) for w in weeks]
    peak = max(totals) or 1
    # sqrt so one huge week doesn't flatten the rest of the range
    level = [math.sqrt(t / peak) * rows for t in totals]
    n = len(level)

    def at(c):
        p = (c + 0.5) / ncol * n - 0.5
        i = max(0, min(n - 1, int(math.floor(p))))
        j = min(n - 1, i + 1)
        f = min(1.0, max(0.0, p - i))
        return level[i] * (1 - f) + level[j] * f

    raw = [at(c) for c in range(ncol)]
    hs = [round((raw[max(0, c - 1)] + 2 * raw[c] + raw[min(ncol - 1, c + 1)]) / 4)
          for c in range(ncol)]

    edge = [[" "] * ncol for _ in range(rows)]
    fill = [[" "] * ncol for _ in range(rows)]
    for c, h in enumerate(hs):
        lh_ = hs[c - 1] if c else h          # no cliff at the frame edge
        rh_ = hs[c + 1] if c + 1 < ncol else h
        if h == 0:
            edge[rows - 1][c] = "_"
            continue
        for lv in range(1, h + 1):          # lv 1 is the bottom row
            y = rows - lv
            open_l, open_r = lv > lh_, lv > rh_
            if lv == h:
                ch = ("^" if open_l and open_r else "/" if open_l else
                      "\\" if open_r else "-")
            elif open_l and open_r:
                ch = "|"
            elif open_l:
                ch = "/"
            elif open_r:
                ch = "\\"
            else:
                depth = h - lv
                fill[y][c] = ":" if depth <= 1 else "."
                continue
            edge[y][c] = ch

    def text(grid, cls):
        return "".join(
            f'<text class="{cls}" x="{left}" y="{top_y + y * LH + FS:.1f}" '
            f'xml:space="preserve">{svgkit.esc("".join(r).rstrip())}</text>'
            for y, r in enumerate(grid) if "".join(r).strip())

    h_px = rows * LH
    body = (
        # base state is the finished range; the rise only plays over it
        f'<clipPath id="rise"><rect x="0" width="{W}" y="{top_y - 2}" '
        f'height="{h_px + 4}">'
        f'<animate attributeName="y" from="{top_y + h_px}" to="{top_y - 2}" '
        f'dur="1.6s" fill="freeze" calcMode="spline" '
        f'keyTimes="0;1" keySplines=".3 0 .1 1"/></rect></clipPath>'
        f'<g clip-path="url(#rise)">{text(fill, "muted")}'
        f'{text(edge, "accent")}</g>')

    # month labels under the column where each month's first week lands
    labels, seen = [], set()
    for i, w in enumerate(weeks):
        d0 = dt.date.fromisoformat(w[0][0])
        m = d0.strftime("%b").lower()
        if m in seen or (i == 0 and d0.day > 7):
            seen.add(m)
            continue
        seen.add(m)
        c = int((i + 0.5) / n * ncol)
        if c < ncol - 3:
            labels.append(f'<text class="muted sm" x="{left + c * CW:.1f}" '
                          f'y="{top_y + h_px + 20}">{m}</text>')
    body += (f'<line class="s-faint" x1="{left}" x2="{W - left}" '
             f'y1="{top_y + h_px + 4}" y2="{top_y + h_px + 4}"/>'
             + "".join(labels))
    return body, h_px + 26


def activity(total, weeks, days, repos):
    cur, longest, best_end = streaks(days)
    active = sum(1 for w in weeks for _, n in w if n)
    figs = [
        (f"{total:,}", "contributions", "last 12 months"),
        (f"{cur}", "day streak", "current"),
        (f"{longest}", "day streak", f"longest, {best_end:%b %Y}".lower()
         if best_end and best_end < dt.date.today() - dt.timedelta(days=1)
         else "longest, ongoing"),
        (f"{active}", "active days", "of the last 365"),
    ]
    col = (W - 48) / 4
    body = []
    for i, (num, label, sub) in enumerate(figs):
        x = 24 + i * col
        body.append(
            f'<text class="fg big" x="{x:.1f}" y="44">{num}</text>'
            f'<text class="fg" x="{x:.1f}" y="64">{label}</text>'
            f'<text class="muted sm" x="{x:.1f}" y="80">{sub}</text>')
        if i:
            body.append(f'<line class="s-faint" x1="{x - 14:.1f}" '
                        f'x2="{x - 14:.1f}" y1="22" y2="82"/>')
    body.append('<text class="muted sm" x="24" y="122">THE YEAR, '
                'ONE PEAK PER WEEK</text>'
                f'<text class="muted sm" x="{W - 24}" y="122" '
                f'text-anchor="end">{repos} public repos</text>')
    r, rh = ridge(weeks, 136)
    body.append(r)
    height = 136 + rh + 8
    css = (f"text{{font-size:{FS}px}}.big{{font-size:30px;font-weight:600}}"
           ".sm{font-size:10.5px;letter-spacing:.04em}"
           "line{stroke-width:1}")
    return svgkit.svg(W, height, "".join(body), weights=(400, 600),
                      extra_css=css)


def langs(by_bytes, by_repo):
    total = sum(by_bytes.values()) or 1
    top = sorted(by_bytes.items(), key=lambda kv: -kv[1])[:6]
    rtop = sorted(by_repo.items(), key=lambda kv: -kv[1])[:6]
    half = (W - 48 - 40) / 2
    body = [
        '<text class="muted sm" x="24" y="18">BY BYTES</text>',
        f'<text class="muted sm" x="{24 + half + 40:.1f}" y="18">'
        'BY REPO, PRIMARY LANGUAGE</text>']

    def rows(items, x0, denom, fmt):
        bar_x, bar_w = x0 + 108, half - 108 - 40
        peak = items[0][1] if items else 1
        out = []
        for i, (name, v) in enumerate(items):
            y = 42 + i * 22
            w = max(2, bar_w * v / peak)
            out.append(
                f'<text class="fg" x="{x0}" y="{y}">{svgkit.esc(name.lower())}</text>'
                f'<rect class="ghost" x="{bar_x}" y="{y - 8}" width="{bar_w:.1f}" '
                f'height="6" rx="1"/>'
                f'<rect class="{"accent" if i == 0 else "muted"}" x="{bar_x}" '
                f'y="{y - 8}" width="{w:.1f}" height="6" rx="1">'
                f'<animate attributeName="width" values="0;0;{w:.1f}" '
                f'keyTimes="0;{i * 0.06:.2f};1" dur="1.2s" fill="freeze" '
                f'calcMode="spline" keySplines="0 0 1 1;.3 0 .1 1"/>'
                f'</rect>'
                f'<text class="muted" x="{x0 + half}" y="{y}" '
                f'text-anchor="end">{svgkit.esc(fmt(v, denom))}</text>')
        return out

    body += rows(top, 24, total,
                 lambda v, d: f"{v / d:.0%}" if v / d >= .005 else "<1%")
    body += rows(rtop, 24 + half + 40, 1, lambda v, d: f"{v}")
    height = 42 + max(len(top), len(rtop)) * 22
    css = f"text{{font-size:{FS}px}}.sm{{font-size:10.5px;letter-spacing:.04em}}"
    return svgkit.svg(W, height, "".join(body), extra_css=css)


def main():
    total, weeks, days = calendar()
    by_bytes, by_repo, repos = languages()
    changed = [name for name, content in (
        ("activity.svg", activity(total, weeks, days, repos)),
        ("langs.svg", langs(by_bytes, by_repo)),
    ) if svgkit.write(name, content)]
    print("changed:", ", ".join(changed) or "nothing")


if __name__ == "__main__":
    main()
