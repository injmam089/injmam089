"""Refresh the dynamic sections of the profile README.

Updates the blocks between these markers:
  <!-- LATEST-PROJECTS:START --> ... <!-- LATEST-PROJECTS:END -->
  <!-- RECENT-ACTIVITY:START --> ... <!-- RECENT-ACTIVITY:END -->
  <!-- LAST-UPDATED:START --> ... <!-- LAST-UPDATED:END -->
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

USER = os.environ.get("GH_USER", "injmam089")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README = "README.md"
SKIP = {USER, "for-testing", "idrees089", "menpower089", "injmam-ansarii", "my-portfolio"}
IST = timezone(timedelta(hours=5, minutes=30))


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def esc(text):
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def ago(iso):
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    days = (datetime.now(timezone.utc) - dt).days
    if days == 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    return dt.astimezone(IST).strftime("%d %b %Y")


def latest_projects(limit=5):
    repos = api(f"/users/{USER}/repos?sort=pushed&per_page=50&type=owner")
    rows = ["| Project | What it does | Language | Updated |", "|---|---|---|---|"]
    for r in repos:
        if r["fork"] or r["archived"] or r["size"] == 0 or r["name"] in SKIP:
            continue
        if not r.get("description"):
            continue
        name = f"[**{r['name']}**]({r['html_url']})"
        if r.get("homepage"):
            name += f" · [live]({r['homepage']})"
        desc = esc(r["description"])
        if len(desc) > 90:
            desc = desc[:90].rsplit(" ", 1)[0].rstrip(",.;:-") + "…"
        rows.append(f"| {name} | {desc} | {r.get('language') or 'Docs'} | {ago(r['pushed_at'])} |")
        if len(rows) - 2 >= limit:
            break
    return "\n".join(rows)


def recent_activity(limit=6):
    events = api(f"/users/{USER}/events/public?per_page=100")
    events.sort(key=lambda e: e["created_at"], reverse=True)
    lines, seen = [], set()
    for e in events:
        repo = e["repo"]["name"]
        short = repo.split("/", 1)[-1]
        if short in SKIP:
            continue
        link = f"[{short}](https://github.com/{repo})"
        p, t = e.get("payload", {}), e["type"]
        if t == "PushEvent":
            msg = f"🔨 Pushed updates to {link}"
        elif t == "CreateEvent" and p.get("ref_type") == "repository":
            msg = f"🆕 Created a new repository {link}"
        elif t == "PullRequestEvent" and p.get("action") in ("opened", "closed"):
            pr = p.get("pull_request", {})
            verb = "Merged" if pr.get("merged") else ("Opened" if p["action"] == "opened" else "Closed")
            num = pr.get("number") or p.get("number")
            msg = f"🔀 {verb} PR [#{num}](https://github.com/{repo}/pull/{num}) in {link}"
        elif t == "ReleaseEvent":
            msg = f"🚀 Released [{p.get('release', {}).get('tag_name', 'a new version')}]({p.get('release', {}).get('html_url')}) of {link}"
        elif t == "IssuesEvent" and p.get("action") == "opened":
            msg = f"📝 Opened an issue in {link}"
        elif t == "WatchEvent" and not repo.startswith(f"{USER}/"):
            msg = f"⭐ Starred {link}"
        else:
            continue
        if msg in seen:
            continue
        seen.add(msg)
        lines.append(f"{len(lines) + 1}. {msg} <sub>· {ago(e['created_at'])}</sub>")
        if len(lines) >= limit:
            break
    return "\n".join(lines) or "_No recent public activity._"


def replace(text, tag, body):
    pattern = re.compile(rf"(<!-- {tag}:START -->)(.*?)(<!-- {tag}:END -->)", re.S)
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    new = replace(text, "LATEST-PROJECTS", latest_projects())
    new = replace(new, "RECENT-ACTIVITY", recent_activity())
    if new != text:
        stamp = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
        new = replace(new, "LAST-UPDATED", f"<sub>🔄 Auto-updated by GitHub Actions · last refresh {stamp}</sub>")
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
