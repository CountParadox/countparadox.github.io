#!/usr/bin/env python3
"""Build the Home Assistant integrations page from the owner's public repositories.

A repository is listed when it is public, not a fork, not archived, not in
config.json's "exclude" list, and has hacs.json plus
custom_components/<domain>/manifest.json. All text comes from that repository:
manifest.json, hacs.json and README.md (see README.md here for the layout).
Only the Python standard library is used.
"""
from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
API = "https://api.github.com"


def api(path: str):
    """GET a GitHub API path. Returns None on 404; any other error stops the build."""
    req = urllib.request.Request(f"{API}/{path}", headers={
        "Accept": "application/vnd.github+json", "User-Agent": "ha-integrations-page"})
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def file_bytes(full_name: str, path: str) -> bytes | None:
    data = api(f"repos/{full_name}/contents/{quote(path)}")
    if not isinstance(data, dict) or data.get("encoding") != "base64":
        return None
    return base64.b64decode(data["content"])


def inline(text: str) -> str:
    """Render the inline Markdown the READMEs use: bold, code and links."""
    out = html.escape(" ".join(text.split()))
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r'<a href="\2">\1</a>', out)
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", out)


def parse_readme(text: str) -> dict:
    text = text.replace("\r\n", "\n")
    intro_part = re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]
    blocks = [b.strip() for b in intro_part.split("\n\n") if b.strip()]
    intro = next((b for b in blocks if not b.startswith(("#", ">", "[!", "!", "<"))), "")
    quote_block = next((b for b in blocks if b.startswith(">")), "")
    tested = re.sub(r"^> ?", "", quote_block, flags=re.M)
    if not tested.startswith("**Tested with"):
        tested = ""
    features = []
    if m := re.search(r"^## Features\n(.*?)(?=^#|\Z)", text, re.M | re.S):
        features = [re.sub(r"\n\s+", " ", item).strip() for item in
                    re.findall(r"^[-*] (.*?)(?=\n[-*] |\n\n|\Z)", m[1], re.M | re.S)]
    return {"intro": intro, "tested": tested, "features": features}


def load(repo: dict) -> dict | None:
    name = repo["full_name"]
    hacs = file_bytes(name, "hacs.json")
    if hacs is None:
        return None
    folders = [e["name"] for e in api(f"repos/{name}/contents/custom_components") or []
               if e["type"] == "dir"]
    for domain in folders:
        raw = file_bytes(name, f"custom_components/{domain}/manifest.json")
        if raw is None:
            continue
        manifest = json.loads(raw)
        item = parse_readme((file_bytes(name, "README.md") or b"").decode("utf-8"))
        item.update(
            repo=repo["name"], url=repo["html_url"], domain=domain,
            name=manifest.get("name", repo["name"]), version=manifest.get("version", ""),
            min_ha=json.loads(hacs).get("homeassistant", ""),
            intro=item["intro"] or repo["description"] or "",
            icon=file_bytes(name, f"custom_components/{domain}/brand/icon.png"))
        return item
    return None


def card(it: dict, owner: str) -> str:
    e = html.escape
    icon = f'<img src="icons/{e(it["domain"])}.png" alt="" width="48" height="48">' if it["icon"] else ""
    link = ("https://my.home-assistant.io/redirect/marketplace_repository/"
            f'?owner={quote(owner)}&repository={quote(it["repo"])}&category=integration')
    meta = []
    if it["version"]:
        meta.append(f'<span class="ver">v{e(it["version"].lstrip("v"))}</span>')
    if it["min_ha"]:
        meta.append(f'<span class="ver">Home Assistant {e(".".join(it["min_ha"].split(".")[:2]))}+</span>')
    caps = "".join(f"\n        <li>{inline(f)}</li>" for f in it["features"])
    return f'''    <article class="card" id="{e(it["domain"])}">
      <div class="card-head">
        {icon}
        <div>
          <h3>{e(it["name"])}</h3>
          <p class="meta">{" ".join(meta)}</p>
        </div>
      </div>
      <p>{inline(it["intro"])}</p>
''' + (f'''      <ul class="caps">{caps}
      </ul>
''' if caps else "") + (f'''      <p class="tested">{inline(it["tested"])}</p>
''' if it["tested"] else "") + f'''      <div class="card-actions">
        <a class="btn btn-primary" href="{e(link)}">Add to Home Assistant</a>
        <a class="link" href="{e(it["url"])}#readme">Setup guide</a>
      </div>
    </article>
'''


def main() -> int:
    config = json.loads((HERE / "config.json").read_text("utf-8"))
    owner, exclude = config["owner"], set(config["exclude"])
    if fixed := os.environ.get("REPOS"):  # local preview: comma-separated names
        repos = [api(f"repos/{owner}/{r}") for r in fixed.split(",")]
    else:
        repos, page = [], 1
        while batch := api(f"users/{owner}/repos?type=owner&per_page=100&page={page}"):
            repos += batch
            page += 1
    items = []
    for repo in repos:
        if repo["private"] or repo["fork"] or repo["archived"] or repo["name"] in exclude:
            continue
        if item := load(repo):
            items.append(item)
    if not items:
        print("No integrations found; keeping the current page.", file=sys.stderr)
        return 1
    items.sort(key=lambda i: i["name"].lower())

    icons = HERE / "icons"
    icons.mkdir(exist_ok=True)
    wanted = {f'{i["domain"]}.png': i["icon"] for i in items if i["icon"]}
    for old in icons.glob("*.png"):
        if old.name not in wanted:
            old.unlink()
    for name, data in wanted.items():
        (icons / name).write_bytes(data)

    page = (HERE / "template.html").read_text("utf-8")
    page = page.replace("{{COUNT}}", str(len(items)))
    page = page.replace("{{CARDS}}", "\n".join(card(i, owner) for i in items))
    (HERE / "index.html").write_text(page, "utf-8")
    print("Listed:", ", ".join(f'{i["name"]} ({i["repo"]})' for i in items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
