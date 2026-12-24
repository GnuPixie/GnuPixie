"""Draws telemetry.svg: contributions of the last year and languages of all own repositories.

STATS_TOKEN needs only "Metadata: read". It cannot read code. Names of repositories are never printed or
drawn, because the logs of this public repository are public too.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "GnuPixie"
API = "https://api.github.com"
COPIED_TREE = 50_000_000    # bytes: more than this is somebody else's source tree, not my code
NOT_WRITTEN = {"HTML", "CSS", "SCSS", "CMake", "Makefile", "ASL", "Assembly", "Batchfile", "Shell", "Dockerfile",
               "Ada", "M4", "TeX", "Roff"}      # markup, build files, dumps and copied parts
SHOWN = 6
MONO = "'IBM Plex Mono', ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace"
SANS = "'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def call(path, token, body=None):
    request = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "telemetry"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def weeks(token):
    query = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions "
             "weeks{contributionDays{contributionCount}}}}}}")
    data = call("/graphql", token, {"query": query, "variables": {"u": USER}})
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return calendar["totalContributions"], [
        sum(day["contributionCount"] for day in week["contributionDays"]) for week in calendar["weeks"]]


def languages(token):
    total, counted, page = Counter(), 0, 1
    while repos := call(f"/user/repos?affiliation=owner&per_page=100&page={page}", token):
        for repo in repos:
            if repo["fork"]:
                continue
            sizes = call(f"/repos/{repo['full_name']}/languages", token)
            if sum(sizes.values()) > COPIED_TREE:
                continue
            mine = {name: size for name, size in sizes.items() if name not in NOT_WRITTEN}
            total.update(mine)
            counted += bool(mine)
        page += 1
    everything = sum(total.values())
    return counted, [(name, size / everything) for name, size in total.most_common(SHOWN)]


def text(x, y, value, fill="#a8a8a8", size=11, anchor="start", kind="mono", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" text-anchor="{anchor}" '
            f'class="{kind}"{extra}>{escape(str(value))}</text>')


def draw(contributions, per_week, counted, shares):
    label = (f"{contributions} contributions in the last year. Languages: "
             + ", ".join(f"{name} {share:.0%}" for name, share in shares))
    out = [('<svg width="860" height="236" viewBox="0 0 860 236" fill="none" xmlns="http://www.w3.org/2000/svg" '
            f'role="img" aria-label="{escape(label)}">'),
           f"<style>.mono{{font-family:{MONO}}}.sans{{font-family:{SANS}}}</style>",
           '<rect x="0.5" y="0.5" width="859" height="235" fill="#161616" stroke="#393939"/>',
           '<rect width="4" height="236" fill="#4589ff"/>',
           '<rect x="4" y="1" width="855" height="34" fill="#1b1b1b"/>',
           '<line x1="4" y1="35" x2="859" y2="35" stroke="#2d2d2d"/>',
           text(24, 22, "SYS://TELEMETRY", "#8d8d8d", extra=' letter-spacing="1.5"'),
           text(836, 22, "PUBLIC + PRIVATE REPOS", "#a8a8a8", anchor="end", extra=' letter-spacing="1"'),
           text(24, 84, f"{contributions:,}", "#f4f4f4", 34, kind="sans", extra=' font-weight="600"'),
           text(24, 106, "contributions in the last year", size=12.5)]
    left, base, height, step = 24, 200, 72, 7.6
    most = max(max(per_week), 1)
    for i, count in enumerate(per_week):
        tall = max(1.5, height * count / most)
        out.append(f'<rect x="{left + i * step:.1f}" y="{base - tall:.1f}" width="5.4" height="{tall:.1f}" rx="1" '
                   f'fill="{"#4589ff" if count else "#393939"}"/>')
    end = left + len(per_week) * step - 2.2
    out += [f'<line x1="{left}" y1="{base + 1}" x2="{end:.1f}" y2="{base + 1}" stroke="#393939"/>',
            text(left, 218, "12 months ago", "#8d8d8d"), text(end, 218, "now", "#8d8d8d", anchor="end"),
            '<line x1="456" y1="52" x2="456" y2="218" stroke="#2d2d2d"/>',
            text(484, 66, f"languages, {counted} own repositories", size=12.5)]
    widest = max((share for _, share in shares), default=1)
    for i, (name, share) in enumerate(shares):
        y = 90 + i * 23
        out += [text(484, y + 4, name, "#f4f4f4", 12),
                f'<rect x="586" y="{y - 4}" width="{max(2, 200 * share / widest):.1f}" height="8" rx="2" fill="#4589ff"/>',
                text(836, y + 4, f"{share:.0%}" if share >= 0.01 else "<1%", size=12, anchor="end")]
    return "\n".join([*out, "</svg>\n"])


def main():
    token = os.environ.get("STATS_TOKEN")
    if not token:
        sys.exit("STATS_TOKEN is missing: add it in Settings, Secrets and variables, Actions")
    try:
        contributions, per_week = weeks(token)
        counted, shares = languages(token)
    except urllib.error.HTTPError as error:         # its text would contain the name of a repository
        sys.exit(f"GitHub answered {error.code}. An expired token gives 401.")
    if not shares:
        sys.exit("no languages found, the old card stays")
    Path("telemetry.svg").write_text(draw(contributions, per_week, counted, shares), encoding="utf-8")
    print(f"{contributions} contributions, {counted} repositories")


if __name__ == "__main__":
    main()
