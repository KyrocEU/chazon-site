#!/usr/bin/env python3
"""Add verified Chazon Instagram Reel links to the public skills page.

The local Chazon post ledger must confirm that the Reel was seen live.
An exact publication time is optional for verified public Reels.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re
from urllib.parse import urlparse


CARD_BY_DAY = {
    "d1": "superpowers",
    "d2": "frontend-design",
    "d3": "ui-ux-pro-max",
    "d4": "browser-use",
    "d5": "rea",
    "d6": "playwright-mcp",
    "d8": "deep-agents",
    "d9": "rea-video",
    "d10": "agents-sdk",
}
CARD_BY_SLOT = {
    "d7-morning": "gstack-design-review",
    "d7-evening": "llm-council",
    "d7-night": "openhands",
    "d8-morning": "deno",
    "d8-night": "n8n-reel-format",
    "d9-morning": "manim",
    "d9-night": "phoenix",
    "d10-morning": "github-agentic-workflows",
    "d10-night": "blender-skills",
    "d11-morning": "ollama-local",
}
DAY_BY_CARD = {card: day for day, card in CARD_BY_DAY.items()}
DAY_BY_CARD.update({card: slot.split("-")[0] for slot, card in CARD_BY_SLOT.items()})
SITE = Path(__file__).resolve().parents[1] / "ai-skills/index.html"


def reel_url(value: str) -> bool:
    parsed = urlparse(value)
    return (parsed.scheme == "https" and parsed.hostname == "www.instagram.com"
            and re.fullmatch(r"/reel/[A-Za-z0-9_-]+/", parsed.path) is not None
            and not parsed.query and not parsed.fragment)


def verified_links(ledger: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    with ledger.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            status = row.get("schedule_status")
            if row.get("platform") != "instagram" or status not in (
                    "published_verified", "published_verified_time_unknown"):
                continue
            match = re.fullmatch(r"(d[1-9]\d*)-(morning|evening|night)",
                                 row.get("content_id", ""))
            url = row.get("post_url", "")
            if not match or not reel_url(url):
                continue
            if status == "published_verified" and not row.get("published_at"):
                continue
            card = CARD_BY_SLOT.get(match.group(), CARD_BY_DAY.get(match.group(1)))
            if not card:
                raise ValueError(f"verified slot {match.group()} lacks a selected skill card")
            found.setdefault(card, url)
    return found


def sync(page: str, links: dict[str, str]) -> tuple[str, list[str]]:
    added: list[str] = []
    for card_id, url in links.items():
        pattern = re.compile(r'(<article id="' + re.escape(card_id) + r'">)(.*?)(</article>)', re.DOTALL)
        match = pattern.search(page)
        if match is None:
            raise ValueError(f"verified card {card_id} is missing from the skills page")
        body = match.group(2)
        day = DAY_BY_CARD[card_id]
        day_label = f"יום {int(day[1:]):02d}"
        body = re.sub(r'(<span class="number">)בקרוב(?= /)',
                      lambda found: found.group(1) + day_label, body, count=1)
        if 'class="watch"' in body:
            page = page[:match.start(2)] + body + page[match.end(2):]
            continue
        source = re.search(r'<a href="https://github\.com/[^\"]+"[^>]*>.*?</a>', body, re.DOTALL)
        if source is None:
            raise ValueError(f"no GitHub source link on card {card_id}")
        watch = f'<a class="watch" href="{url}" rel="noopener noreferrer">לצפייה בפרק ↗</a>'
        body = body[:source.start()] + '<div class="card-links">' + source.group() + watch + '</div>' + body[source.end():]
        page = page[:match.start(2)] + body + page[match.end(2):]
        added.append(card_id)
    return page, added


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--site", type=Path, default=SITE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    original = args.site.read_text(encoding="utf-8")
    updated, added = sync(original, verified_links(args.ledger))
    if added and not args.dry_run:
        args.site.write_text(updated, encoding="utf-8")
    print("added: " + (", ".join(added) if added else "none"))


if __name__ == "__main__":
    main()
