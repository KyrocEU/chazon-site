#!/usr/bin/env python3
"""Add verified Chazon videos to their skill cards and the video search index.

Use the post ledger for Instagram and TikTok and public channel observations for YouTube.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import re
from typing import NamedTuple
from urllib.parse import urlparse


CARD_BY_DAY = {
    "d1": "superpowers",
    "d2": "frontend-design",
    "d3": "ui-ux-pro-max",
    "d4": "browser-use",
    "d5": "rea",
    "d6": "playwright-mcp",
    "d8": "deep-agents",
    "d10": "agents-sdk",
}
CARD_BY_SLOT = {
    "d7-morning": "gstack-design-review",
    "d7-evening": "llm-council",
    "d7-night": "openhands",
    "d8-morning": "deno",
    "d8-night": "n8n-reel-format",
    "d9-morning": "manim",
    "d9-evening": "agent-reach",
    "d9-night": "rapier",
    "d10-morning": "github-agentic-workflows",
    "d10-night": "blender-skills",
    "d11-morning": "ollama-local",
}
CARD_BY_SPECIAL = {
    "community-making-motion": "making-motion",
    "community-making-motion-recap": "making-motion",
    "community-making-motion-trend-part-1": "making-motion",
    "community-making-motion-trend-part-2": "making-motion",
    "community-making-motion-trend-original": "making-motion",
    "claude-lab-ep02-omniroute": "omniroute",
    "claude-lab-ep05-find-skills-impeccable": "find-skills-impeccable",
    "claude-lab-ep06-magen-launch": "magen-launch",
    "claude-lab-graphify": "graphify",
}
DAY_BY_CARD = {card: day for day, card in CARD_BY_DAY.items()}
DAY_BY_CARD.update({card: slot.split("-")[0] for slot, card in CARD_BY_SLOT.items()})
SITE = Path(__file__).resolve().parents[1] / "ai-skills/index.html"
YOUTUBE_CHANNEL = "https://www.youtube.com/@chazonassistanthe"
YOUTUBE_CHANNEL_ID = "UCteZInievJGELU_2tGE4nWg"
YOUTUBE_SHORT = re.compile(r"https://www\.youtube\.com/shorts/([A-Za-z0-9_-]{11})")
TIKTOK_VIDEO = re.compile(r"https://www\.tiktok\.com/@chazon\.ai/video/[0-9]+")
WATCH_LINKS = {
    "instagram": ("watch", "Instagram ↗"),
    "tiktok": ("watch-tiktok", "TikTok ↗"),
    "youtube": ("watch-youtube", "YouTube ↗"),
}


class Clip(NamedTuple):
    card_id: str
    url: str
    views: int = -1


def reel_url(value: str) -> bool:
    parsed = urlparse(value)
    return (parsed.scheme == "https" and parsed.netloc == "www.instagram.com"
            and re.fullmatch(r"/reel/[A-Za-z0-9_-]+/", parsed.path) is not None
            and not parsed.query and not parsed.fragment)


def ledger_clips(ledger: Path, *, platform: str) -> list[Clip]:
    clips = []
    valid_url = reel_url if platform == "instagram" else TIKTOK_VIDEO.fullmatch
    with ledger.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            status = row.get("schedule_status")
            if row.get("platform") != platform or status not in (
                    "published_verified", "published_verified_time_unknown"):
                continue
            content_id = row.get("content_id", "")
            match = re.fullmatch(r"(d[1-9]\d*)-(morning|evening|night)", content_id)
            card = CARD_BY_SPECIAL.get(content_id)
            url = row.get("post_url", "")
            if (not match and not card) or not valid_url(url):
                continue
            if status == "published_verified" and not row.get("published_at"):
                continue
            if match:
                card = CARD_BY_SLOT.get(content_id, CARD_BY_DAY.get(match.group(1)))
            if not card:
                raise ValueError(f"verified slot {content_id} lacks a selected skill card")
            views = row.get("views") or ""
            rank = int(views) if platform == "tiktok" and views.isdecimal() else -1
            clips.append(Clip(card, url, rank))
    return clips


def preferred_links(clips: list[Clip]) -> dict[str, str]:
    selected: dict[str, Clip] = {}
    for clip in clips:
        if clip.card_id not in selected or clip.views > selected[clip.card_id].views:
            selected[clip.card_id] = clip
    return {card: clip.url for card, clip in selected.items()}


def youtube_clips(manifest: Path, observations: Path, evidence: Path | None = None) -> list[Clip]:
    channel = json.loads(manifest.read_text(encoding="utf-8"))
    if channel.get("channel") != YOUTUBE_CHANNEL or channel.get("channel_id") != YOUTUBE_CHANNEL_ID:
        raise ValueError("YouTube manifest does not match the Chazon business channel")
    public_shorts = {}
    with observations.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            match = re.fullmatch(r"[A-Za-z0-9_-]{11}", row.get("video_id", ""))
            if not match or row.get("source_url") not in (
                f"{YOUTUBE_CHANNEL}/shorts", f"https://www.youtube.com/shorts/{match.group()}",
            ):
                continue
            try:
                at = datetime.fromisoformat(row["observed_at"])
                views = int(row["views"])
            except (KeyError, TypeError, ValueError):
                continue
            key = (row.get("content_id"), match.group())
            if at.tzinfo is not None and views >= 0 and (
                key not in public_shorts or at > public_shorts[key][0]
            ):
                public_shorts[key] = (at, views)

    clips = []
    for entry in channel["shorts"]:
        url = entry.get("url", "")
        match = YOUTUBE_SHORT.fullmatch(url)
        content_id = entry.get("content_id", "")
        observation = public_shorts.get((content_id, match.group(1))) if match else None
        if observation is None and not (match and evidence and re.fullmatch(r"[a-z0-9-]{1,80}", content_id)
                and youtube_sighting(evidence / f"{content_id}.json", entry, match.group(1))):
            continue
        card = CARD_BY_SPECIAL.get(content_id) or CARD_BY_SLOT.get(content_id) or CARD_BY_DAY.get(content_id.split("-")[0])
        if card:
            clips.append(Clip(card, url, observation[1] if observation else -1))
    return clips


def youtube_sighting(path: Path, entry: dict, video_id: str) -> bool:
    try:
        sighting = json.loads(path.read_text(encoding="utf-8"))
        first_seen = datetime.fromisoformat(sighting["first_seen_at"])
        scheduled = datetime.fromisoformat(entry["scheduled_at"]) if entry.get("scheduled_at") else None
        return (first_seen.tzinfo is not None and (scheduled is None or first_seen >= scheduled)
                and sighting.get("channel_id") == YOUTUBE_CHANNEL_ID
                and sighting.get("content_id") == entry["content_id"]
                and sighting.get("source_url") == entry["url"] and sighting.get("video_id") == video_id)
    except (OSError, KeyError, TypeError, ValueError):
        return False


def sync_clip_index(page: str, platforms: dict[str, list[Clip]]) -> tuple[str, list[str]]:
    marker = re.search(r'(<script type="application/json" id="verified-clip-index">)(.*?)(</script>)',
                       page, re.DOTALL)
    if marker is None:
        raise ValueError("the skills page is missing its verified clip index")
    index = json.loads(marker.group(2))
    changed_cards: set[str] = set()
    for platform, clips in platforms.items():
        by_url: dict[str, str] = {}
        for clip in clips:
            assigned = by_url.setdefault(clip.url, clip.card_id)
            if assigned != clip.card_id:
                raise ValueError(f"a verified {platform} clip is mapped to more than one skill")
        previous = index.get(platform, {})
        changed_cards.update(card for _, card in previous.items() ^ by_url.items())
        index[platform] = by_url
    if not changed_cards:
        return page, []
    payload = json.dumps(index, sort_keys=True, separators=(",", ":"))
    return page[:marker.start(2)] + payload + page[marker.end(2):], sorted(changed_cards)


def sync(page: str, links: dict[str, str], *, platform: str = "instagram") -> tuple[str, list[str]]:
    css_class, label = WATCH_LINKS[platform]
    added: list[str] = []
    for card_id, url in links.items():
        pattern = re.compile(r'(<article id="' + re.escape(card_id) + r'"(?:\s+[^>]*)?>)(.*?)(</article>)', re.DOTALL)
        match = pattern.search(page)
        if match is None:
            raise ValueError(f"verified card {card_id} is missing from the skills page")
        body = match.group(2)
        day = DAY_BY_CARD.get(card_id)
        if day:
            day_label = f"יום {int(day[1:]):02d}"
            body = re.sub(r'(<span class="number">)בקרוב(?= /)',
                          lambda found: found.group(1) + day_label, body, count=1)
        if f'class="{css_class}"' in body:
            if body != match.group(2):
                page = page[:match.start(2)] + body + page[match.end(2):]
                added.append(card_id)
            continue
        watch = f'<a class="{css_class}" href="{url}" rel="noopener noreferrer">{label}</a>'
        group = re.search(r'<div class="card-links">.*?</div>', body, re.DOTALL)
        if group:
            end = group.end() - len("</div>")
            body = body[:end] + watch + body[end:]
        else:
            source = re.search(r'<a href="https://github\.com/[^\"]+"[^>]*>.*?</a>', body, re.DOTALL)
            if source is None:
                raise ValueError(f"no GitHub source link on card {card_id}")
            body = (body[:source.start()] + '<div class="card-links">' + source.group()
                    + watch + '</div>' + body[source.end():])
        if platform != "instagram":
            body = body.replace('>לצפייה בפרק ↗</a>', '>Instagram ↗</a>')
        page = page[:match.start(2)] + body + page[match.end(2):]
        added.append(card_id)
    return page, added


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--youtube-manifest", type=Path)
    parser.add_argument("--youtube-observations", type=Path)
    parser.add_argument("--youtube-publication-evidence", type=Path)
    parser.add_argument("--site", type=Path, default=SITE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if bool(args.youtube_manifest) != bool(args.youtube_observations) or (
            args.youtube_publication_evidence and not args.youtube_manifest):
        parser.error("supply both the YouTube manifest and public observations")
    original = args.site.read_text(encoding="utf-8")
    platforms = {platform: ledger_clips(args.ledger, platform=platform) for platform in ("instagram", "tiktok")}
    if args.youtube_manifest:
        platforms["youtube"] = youtube_clips(args.youtube_manifest, args.youtube_observations,
                                             args.youtube_publication_evidence)
    updated, added = original, []
    for platform, clips in platforms.items():
        updated, watch_cards = sync(updated, preferred_links(clips), platform=platform)
        added.extend(watch_cards)
    updated, indexed_cards = sync_clip_index(updated, platforms)
    added = list(dict.fromkeys([*added, *indexed_cards]))
    if updated != original and not args.dry_run:
        args.site.write_text(updated, encoding="utf-8")
    print("added: " + (", ".join(added) if added else "none"))


if __name__ == "__main__":
    main()
