#!/usr/bin/env python3
"""Build-time static SEO generator for Orange Dev Network (GitHub Actions).

Fetches public JSON from bitcoindatalabs/orange-dev-data (or reads local fallback) and
pre-renders crawlable HTML for Bitcoin Core Maintainers, Top Contributors, and
dedicated maintainer profiles (/maintainers/<login>/index.html) into OUT_DIR without
committing generated HTML to Git. Omits personal contributor locations per privacy policy.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://network.bitcoindatalabs.org"
RAW_CONTRIB = "https://raw.githubusercontent.com/bitcoindatalabs/orange-dev-data/main/output/tracker/contributors_rich.json"
LOCAL_CONTRIB = Path("/home/sorukumar/dev/github/orange-dev-data/output/tracker/contributors_rich.json")
ORG = {
    "@type": "Organization",
    "@id": "https://bitcoindatalabs.org/#organization",
    "name": "Bitcoin Data Labs",
    "url": "https://bitcoindatalabs.org/",
}


def load_contributors() -> list[dict]:
    if LOCAL_CONTRIB.exists():
        return json.loads(LOCAL_CONTRIB.read_text(encoding="utf-8"))
    req = urllib.request.Request(RAW_CONTRIB, headers={"User-Agent": "BDL-SEO-Builder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


# Automation accounts that carry maintainer metadata because maintainers run them. They can have no
# login, so names are checked too.
AUTOMATION_ACCOUNTS = {"merge-script", "bitcoin-core-merge-script"}


def is_automation(c: dict) -> bool:
    return any(str(c.get(k) or "").strip().lower() in AUTOMATION_ACCOUNTS for k in ("login", "name"))


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", s.lower()).strip("-") or "contributor"


def render_maintainer_page(m: dict, all_maintainers: list[dict], as_of: str) -> str:
    login = (m.get("login") or "").strip()
    slug = slugify(login or m.get("name") or "maintainer")
    name = (m.get("name") or login or "Bitcoin Core Maintainer").strip()
    status = str(m.get("maintainer_status") or "maintainer").title()
    commits = int(m.get("total_commits") or 0)
    cohort = m.get("cohort_year") or "—"
    last_yr = m.get("last_active_year") or "—"
    uid = str(m.get("id") or "")
    url = f"{BASE_URL}/maintainers/{slug}/"
    title = f"{name} (@{login}) — Bitcoin Core Maintainer Profile & History | Bitcoin Data Labs" if login else f"{name} — Bitcoin Core Maintainer Profile | Bitcoin Data Labs"
    desc = (
        f"{name} ({'@' + login + ', ' if login else ''}{status} Bitcoin Core maintainer): "
        f"{commits:,} attributed commits in bitcoin/bitcoin (active {cohort}–{last_yr}). Open-source governance telemetry by Bitcoin Data Labs."
    )
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc, "dateModified": as_of, "publisher": ORG},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Bitcoin Data Labs", "item": "https://bitcoindatalabs.org/"},
                {"@type": "ListItem", "position": 2, "name": "Bitcoin Core Maintainers", "item": f"{BASE_URL}/maintainers.html"},
                {"@type": "ListItem", "position": 3, "name": name, "item": url},
            ]},
        ],
    }
    roster_rows = "\n".join(
        f'          <tr><td><a href="../{html.escape(slugify(x.get("login") or x.get("name") or ""))}/">{html.escape(str(x.get("name") or x.get("login")))}</a></td>'
        f'<td>@{html.escape(str(x.get("login") or "—"))}</td><td>{html.escape(str(x.get("maintainer_status") or "").title())}</td>'
        f'<td>{int(x.get("total_commits") or 0):,}</td><td>{x.get("cohort_year") or "—"}&ndash;{x.get("last_active_year") or "—"}</td></tr>'
        for x in all_maintainers
    )
    gh_btn = f'<a class="btn-secondary" href="https://github.com/{html.escape(login)}" target="_blank" rel="noopener">GitHub @{html.escape(login)} &nearr;</a>' if login else ""
    prof_btn = f'<a class="btn-primary" href="../../profile.html?uuid={html.escape(uid)}">Open Interactive Developer Profile</a>' if uid else '<a class="btn-primary" href="../../maintainers.html">Open Maintainers Dashboard</a>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:url" content="{url}">
  <link rel="icon" type="image/png" href="https://bitcoindatalabs.org/favicon.png">
  <script type="application/ld+json">
{json.dumps(ld, indent=2, ensure_ascii=False)}
  </script>
  <style>
    :root {{ --bg:#0b0f17; --card:#131a26; --border:#243044; --text:#e6edf3; --muted:#8ea0b8; --accent:#f7931a; }}
    body {{ margin:0; font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
    .wrap {{ max-width:960px; margin:0 auto; padding:2rem 1.25rem 4rem; }}
    .crumb {{ font-size:.875rem; color:var(--muted); margin-bottom:1.25rem; }}
    .crumb a {{ color:var(--muted); text-decoration:none; }}
    .crumb a:hover {{ color:var(--accent); }}
    h1 {{ font-size:clamp(1.65rem,3vw,2.3rem); margin:0 0 .5rem; }}
    .lead {{ color:var(--muted); font-size:1.02rem; margin:0 0 1.4rem; max-width:72ch; }}
    .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:.9rem; margin:1.25rem 0 1.75rem; }}
    .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:.95rem 1.1rem; }}
    .kpi-label {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); }}
    .kpi-val {{ font-size:1.45rem; font-weight:700; margin-top:.2rem; }}
    .kpi-val.accent {{ color:var(--accent); }}
    .actions {{ display:flex; flex-wrap:wrap; gap:.75rem; margin:1.25rem 0 2rem; }}
    .btn-primary, .btn-secondary {{ display:inline-block; padding:.6rem 1.1rem; border-radius:8px; text-decoration:none; font-weight:600; font-size:.9rem; }}
    .btn-primary {{ background:var(--accent); color:#0b0f17; }}
    .btn-secondary {{ background:var(--card); color:var(--text); border:1px solid var(--border); }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:1.25rem; margin-bottom:1.5rem; overflow-x:auto; }}
    table {{ width:100%; border-collapse:collapse; font-size:.9rem; }}
    th, td {{ text-align:left; padding:.5rem .6rem; border-bottom:1px solid var(--border); }}
    th {{ color:var(--muted); font-weight:600; }}
    td a {{ color:var(--text); text-decoration:none; }}
    td a:hover {{ color:var(--accent); }}
  </style>
</head>
<body>
  <main class="wrap">
    <nav class="crumb" aria-label="Breadcrumb">
      <a href="https://bitcoindatalabs.org/">Bitcoin Data Labs</a> &rsaquo;
      <a href="../../maintainers.html">Bitcoin Core Maintainers</a> &rsaquo;
      <span>{html.escape(name)}</span>
    </nav>
    <h1>{html.escape(name)} — Bitcoin Core Maintainer</h1>
    <p class="lead">{html.escape(desc)}</p>
    <div class="kpi-grid">
      <div class="kpi"><div class="kpi-label">Maintainer Status</div><div class="kpi-val accent">{html.escape(status)}</div></div>
      <div class="kpi"><div class="kpi-label">Bitcoin Core Commits</div><div class="kpi-val">{commits:,}</div></div>
      <div class="kpi"><div class="kpi-label">Active Years</div><div class="kpi-val">{cohort}&ndash;{last_yr}</div></div>
      <div class="kpi"><div class="kpi-label">GitHub Handle</div><div class="kpi-val" style="font-size:1.15rem;">@{html.escape(login or "—")}</div></div>
    </div>
    <div class="actions">
      {prof_btn}
      {gh_btn}
      <a class="btn-secondary" href="https://orange-dev.bitcoindatalabs.org/releases.html">Bitcoin Core Releases</a>
      <a class="btn-secondary" href="https://orange-dev.bitcoindatalabs.org/reports.html">State of Bitcoin Core</a>
    </div>
    <section class="card">
      <h2>All Tracked Bitcoin Core Maintainers ({len(all_maintainers)})</h2>
      <table>
        <thead><tr><th>Name</th><th>GitHub</th><th>Status</th><th>Commits</th><th>Active Years</th></tr></thead>
        <tbody>
{roster_rows}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else repo_root / "_site"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    ignore = shutil.ignore_patterns(".git", ".github", "_site", ".DS_Store", "*.pyc", "__pycache__")
    shutil.copytree(repo_root, out_dir, ignore=ignore)

    as_of = dt.date.today().isoformat()
    contribs = load_contributors()
    maintainers = [c for c in contribs if c.get("is_maintainer") and not is_automation(c)]
    maintainers.sort(key=lambda x: (0 if str(x.get("maintainer_status")).lower() == "active" else 1, -int(x.get("total_commits") or 0)))

    mdir = out_dir / "maintainers"
    mdir.mkdir(parents=True, exist_ok=True)
    m_urls = []
    for m in maintainers:
        slug = slugify(m.get("login") or m.get("name") or "")
        pdir = mdir / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(render_maintainer_page(m, maintainers, as_of), encoding="utf-8")
        m_urls.append(f"{BASE_URL}/maintainers/{slug}/")

    m_rows = "\n".join(
        f'          <tr><td><a href="maintainers/{html.escape(slugify(x.get("login") or x.get("name") or ""))}/">{html.escape(str(x.get("name") or x.get("login")))}</a></td>'
        f'<td>@{html.escape(str(x.get("login") or "—"))}</td><td>{html.escape(str(x.get("maintainer_status") or "").title())}</td>'
        f'<td>{int(x.get("total_commits") or 0):,}</td><td>{x.get("cohort_year") or "—"}&ndash;{x.get("last_active_year") or "—"}</td></tr>'
        for x in maintainers
    )
    m_section = f"""
    <section id="maintainers-seo-roster" aria-label="Bitcoin Core Maintainers Roster" style="max-width:1200px;margin:2rem auto;padding:1.5rem;border-top:1px solid rgba(128,128,128,0.2);">
      <h2 style="font-size:1.25rem;margin:0 0 .5rem;">Bitcoin Core Maintainers Roster ({len(maintainers)} Active &amp; Emeritus, as of {as_of})</h2>
      <p style="opacity:.82;font-size:.9rem;margin:0 0 1rem;">Open-source commit-access history and contribution metrics from <code>bitcoin/bitcoin</code> git telemetry (Source: Bitcoin Data Labs).</p>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:.88rem;">
          <thead><tr style="text-align:left;border-bottom:1px solid rgba(128,128,128,0.25);"><th style="padding:.4rem;">Maintainer</th><th style="padding:.4rem;">GitHub</th><th style="padding:.4rem;">Status</th><th style="padding:.4rem;">Commits</th><th style="padding:.4rem;">Active Years</th></tr></thead>
          <tbody>
{m_rows}
          </tbody>
        </table>
      </div>
    </section>
"""
    for fname in ("maintainers.html", "index.html"):
        hp = out_dir / fname
        if hp.exists():
            txt = hp.read_text(encoding="utf-8")
            if "maintainers-seo-roster" not in txt:
                hp.write_text(re.sub(r"(</body>)", lambda mm: m_section + mm.group(1), txt, count=1, flags=re.I), encoding="utf-8")

    top50 = sorted(contribs, key=lambda x: -int(x.get("total_commits") or 0))[:50]
    c_rows = "\n".join(
        f'          <tr><td>#{i}</td><td>{html.escape(str(x.get("name") or x.get("login") or "—"))}</td>'
        f'<td>@{html.escape(str(x.get("login") or "—"))}</td><td>{int(x.get("total_commits") or 0):,}</td><td>{x.get("cohort_year") or "—"}&ndash;{x.get("last_active_year") or "—"}</td></tr>'
        for i, x in enumerate(top50, 1)
    )
    dir_p = out_dir / "directory.html"
    if dir_p.exists():
        dtxt = dir_p.read_text(encoding="utf-8")
        c_section = f"""
    <section id="contributors-seo-top50" aria-label="Top 50 Bitcoin Core Contributors" style="max-width:1200px;margin:2rem auto;padding:1.5rem;border-top:1px solid rgba(128,128,128,0.2);">
      <h2 style="font-size:1.25rem;margin:0 0 .5rem;">Top 50 Bitcoin Core Contributors by Commits (of {len(contribs):,} Tracked)</h2>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:.88rem;">
          <thead><tr style="text-align:left;border-bottom:1px solid rgba(128,128,128,0.25);"><th style="padding:.4rem;">Rank</th><th style="padding:.4rem;">Contributor</th><th style="padding:.4rem;">GitHub</th><th style="padding:.4rem;">Commits</th><th style="padding:.4rem;">Active Years</th></tr></thead>
          <tbody>
{c_rows}
          </tbody>
        </table>
      </div>
    </section>
"""
        if "contributors-seo-top50" not in dtxt:
            dir_p.write_text(re.sub(r"(</body>)", lambda mm: c_section + mm.group(1), dtxt, count=1, flags=re.I), encoding="utf-8")

    sm_urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/maintainers.html",
        f"{BASE_URL}/directory.html",
        f"{BASE_URL}/contributors.html",
        f"{BASE_URL}/network.html",
    ] + m_urls
    (out_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(f"  <url><loc>{u}</loc><lastmod>{as_of}</lastmod></url>" for u in sm_urls)
        + "\n</urlset>\n",
        encoding="utf-8",
    )
    print(f"Built orange-dev-network SEO site into {out_dir}: {len(maintainers)} maintainer pages ({len(sm_urls)} sitemap URLs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
