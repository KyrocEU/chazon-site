import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "sync_skill_watch_links", Path(__file__).with_name("sync-skill-watch-links.py"))
assert SPEC and SPEC.loader
syncer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(syncer)


class SkillWatchSyncTests(unittest.TestCase):
    def test_youtube_links_need_a_matching_public_observation(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "shorts.json"
            metrics = Path(directory) / "views.csv"
            channel = syncer.YOUTUBE_CHANNEL
            manifest.write_text(json.dumps({
                "channel": channel, "channel_id": syncer.YOUTUBE_CHANNEL_ID,
                "shorts": [
                    {"content_id": "d1-morning", "url": "https://www.youtube.com/shorts/AAAAABBBBB1"},
                    {"content_id": "d1-night", "url": "https://www.youtube.com/shorts/AAAAABBBBB2"},
                    {"content_id": "claude-lab-ep02-omniroute", "url": "https://www.youtube.com/shorts/AAAAABBBBB3"},
                    {"content_id": "d7-night", "url": "https://www.youtube.com/shorts/AAAAABBBBB4"},
                ]
            }))
            metrics.write_text(
                "observed_at,content_id,video_id,source_url,views\n"
                f"2026-12-12T07:00:00+02:00,d1-morning,AAAAABBBBB1,{channel}/shorts,20\n"
                f"2026-12-12T07:00:00+02:00,d1-night,AAAAABBBBB2,{channel}/shorts,57\n"
                f"2026-12-12T07:00:00+02:00,claude-lab-ep02-omniroute,AAAAABBBBB3,{channel}/shorts,400\n"
                "2026-12-12T07:00:00+02:00,d7-night,AAAAABBBBB4,https://www.youtube.com/@other/shorts,81\n"
            )
            clips = syncer.youtube_clips(manifest, metrics)
            self.assertEqual(syncer.preferred_links(clips), {
                "superpowers": "https://www.youtube.com/shorts/AAAAABBBBB2",
                "omniroute": "https://www.youtube.com/shorts/AAAAABBBBB3",
            })
            self.assertEqual([clip.url.rsplit('/', 1)[-1] for clip in clips],
                             ["AAAAABBBBB1", "AAAAABBBBB2", "AAAAABBBBB3"])

    def test_youtube_sighting_can_verify_a_short_without_a_view_counter(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            manifest = folder / "shorts.json"
            metrics = folder / "views.csv"
            vid = "AAAAABBBBB1"
            name = "claude-lab-ep06-magen-launch"
            url = f"https://www.youtube.com/shorts/{vid}"
            manifest.write_text(json.dumps({"channel": syncer.YOUTUBE_CHANNEL,
                "channel_id": syncer.YOUTUBE_CHANNEL_ID,
                "shorts": [{"content_id": name, "url": url, "scheduled_at": "2026-12-13T09:00:00+02:00"}]}))
            metrics.write_text("observed_at,content_id,video_id,source_url,views\n")
            receipt = folder / f"{name}.json"
            sighting = {"content_id": name, "video_id": vid, "source_url": url,
                        "channel_id": syncer.YOUTUBE_CHANNEL_ID, "first_seen_at": "2026-12-13T09:00:25+02:00"}
            receipt.write_text(json.dumps(sighting))
            self.assertEqual(syncer.youtube_clips(manifest, metrics, folder), [syncer.Clip("magen-launch", url)])
            for change in ({"video_id": "AAAAABBBBB2"}, {"channel_id": "other"},
                           {"first_seen_at": "2026-12-13T08:59:00+02:00"}):
                receipt.write_text(json.dumps({**sighting, **change}))
                self.assertEqual(syncer.youtube_clips(manifest, metrics, folder), [])

    def test_platform_links_share_a_single_group_in_either_order(self):
        page = ('<article id="n8n-reel-format"><span class="number">בקרוב / אוטומציה</span>'
                '<a href="https://github.com/n8n-io/n8n">GitHub</a></article>')
        links = {
            "youtube": {"n8n-reel-format": "https://www.youtube.com/shorts/AAAAABBBBB1"},
            "instagram": {"n8n-reel-format": "https://www.instagram.com/reel/Format/"},
            "tiktok": {"n8n-reel-format": "https://www.tiktok.com/@chazon.ai/video/7710000000000000000"},
        }
        for order in (("youtube", "instagram", "tiktok"), ("tiktok", "instagram", "youtube")):
            updated = page
            for platform in order:
                updated, _ = syncer.sync(updated, links[platform], platform=platform)
            self.assertEqual(updated.count('class="card-links"'), 1)
            self.assertIn('class="watch-youtube"', updated)
            self.assertIn('class="watch"', updated)
            self.assertIn('class="watch-tiktok"', updated)
            self.assertEqual(syncer.sync(updated, links["youtube"], platform="youtube"), (updated, []))

    def test_tiktok_uses_verified_chazon_posts_and_skips_scheduled_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "posts.csv"
            ledger.write_text(
                "content_id,platform,schedule_status,published_at,post_url,views\n"
                "d6-morning,tiktok,scheduled,,https://www.tiktok.com/@chazon.ai/video/1,10000\n"
                "d4-morning,tiktok,published_verified_time_unknown,,https://www.tiktok.com/@chazon.ai/video/2,130\n"
                "d4-evening,tiktok,published_verified_time_unknown,,https://www.tiktok.com/@chazon.ai/video/3,280\n"
                "d4-night,tiktok,published_verified_time_unknown,,https://www.tiktok.com/@someone/video/4,9000\n"
            )
            clips = syncer.ledger_clips(ledger, platform="tiktok")
            self.assertEqual(syncer.preferred_links(clips), {
                "browser-use": "https://www.tiktok.com/@chazon.ai/video/3",
            })
            self.assertEqual([clip.url.rsplit('/', 1)[-1] for clip in clips], ["2", "3"])

    def test_only_verified_future_day_gets_watch_link(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "posts.csv"
            ledger.write_text(
                "content_id,platform,schedule_status,published_at,post_url\n"
                "d6-morning,instagram,scheduled,,https://www.instagram.com/reel/Old/\n"
                "d7-morning,instagram,published_verified,2026-12-13T09:00:00+02:00,https://www.instagram.com/reel/Morning/\n"
                "d7-evening,instagram,published_verified,2026-12-13T18:30:00+02:00,https://www.instagram.com/reel/Council/\n"
                "d7-night,instagram,published_verified,2026-12-13T21:30:00+02:00,https://www.instagram.com/reel/OpenHands/\n"
                "d8-morning,instagram,published_verified,2026-12-14T09:00:00+02:00,https://www.instagram.com/reel/Deno/\n"
                "d8-evening,instagram,published_verified,2026-12-14T18:30:00+02:00,https://www.instagram.com/reel/Real/\n"
                "d8-night,instagram,published_verified,2026-12-14T21:30:00+02:00,https://www.instagram.com/reel/Format/\n"
                "d9-morning,instagram,published_verified,2026-12-15T09:00:00+02:00,https://www.instagram.com/reel/Manim/\n"
                "d9-evening,instagram,published_verified,2026-12-15T18:30:00+02:00,https://www.instagram.com/reel/AgentReach/\n"
                "d9-night,instagram,published_verified,2026-12-15T21:30:00+02:00,https://www.instagram.com/reel/Rapier/\n"
                "d10-morning,instagram,published_verified,2026-12-16T09:00:00+02:00,https://www.instagram.com/reel/Workflow/\n"
                "d10-evening,instagram,published_verified,2026-12-16T18:30:00+02:00,https://www.instagram.com/reel/Handoff/\n"
                "d10-night,instagram,published_verified,2026-12-16T21:30:00+02:00,https://www.instagram.com/reel/Blender/\n"
                "d11-morning,instagram,published_verified,2026-12-17T09:00:00+02:00,https://www.instagram.com/reel/Ollama/\n",
                encoding="utf-8")
            links = syncer.preferred_links(syncer.ledger_clips(ledger, platform="instagram"))
            self.assertEqual(links, {
                "gstack-design-review": "https://www.instagram.com/reel/Morning/",
                "llm-council": "https://www.instagram.com/reel/Council/",
                "openhands": "https://www.instagram.com/reel/OpenHands/",
                "deno": "https://www.instagram.com/reel/Deno/",
                "deep-agents": "https://www.instagram.com/reel/Real/",
                "n8n-reel-format": "https://www.instagram.com/reel/Format/",
                "manim": "https://www.instagram.com/reel/Manim/",
                "agent-reach": "https://www.instagram.com/reel/AgentReach/",
                "rapier": "https://www.instagram.com/reel/Rapier/",
                "github-agentic-workflows": "https://www.instagram.com/reel/Workflow/",
                "agents-sdk": "https://www.instagram.com/reel/Handoff/",
                "blender-skills": "https://www.instagram.com/reel/Blender/",
                "ollama-local": "https://www.instagram.com/reel/Ollama/",
            })

    def test_verified_release_replaces_coming_soon_and_is_idempotent(self):
        page = ('<article id="deep-agents"><span class="number">בקרוב / סוכנים</span>'
                '<a href="https://github.com/langchain-ai/deepagents">GitHub</a></article>')
        links = {"deep-agents": "https://www.instagram.com/reel/Real/"}
        updated, added = syncer.sync(page, links)
        self.assertEqual(added, ["deep-agents"])
        self.assertIn("יום 08 / סוכנים", updated)
        self.assertIn('class="watch"', updated)
        again, added_again = syncer.sync(updated, links)
        self.assertEqual(again, updated)
        self.assertEqual(added_again, [])

    def test_public_reel_can_be_linked_without_exact_publication_time(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "posts.csv"
            ledger.write_text(
                "content_id,platform,schedule_status,published_at,post_url\n"
                "d6-morning,instagram,scheduled,,https://www.instagram.com/reel/Pending/\n"
                "d6-evening,instagram,published_verified_time_unknown,,https://www.instagram.com/reel/Observed/\n"
                "d8-morning,instagram,published_verified,,https://www.instagram.com/reel/Incomplete/\n",
                encoding="utf-8")
            self.assertEqual(syncer.preferred_links(syncer.ledger_clips(ledger, platform="instagram")), {
                "playwright-mcp": "https://www.instagram.com/reel/Observed/",
            })

    def test_verified_community_recap_is_indexed_alongside_the_original(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "posts.csv"
            ledger.write_text(
                "content_id,platform,schedule_status,published_at,post_url\n"
                "community-making-motion,instagram,published_verified,2026-12-10T13:41:38+02:00,"
                "https://www.instagram.com/reel/Original/\n"
                "community-making-motion-recap,instagram,published_verified_time_unknown,,"
                "https://www.instagram.com/reel/Recap/\n",
                encoding="utf-8")
            imports = syncer.ledger_clips(ledger, platform="instagram")
            self.assertEqual([(clip.card_id, clip.url.split("/")[-2]) for clip in imports],
                             [("making-motion", "Original"), ("making-motion", "Recap")])

    def test_unselected_day_is_not_silently_omitted(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "posts.csv"
            ledger.write_text(
                "content_id,platform,schedule_status,published_at,post_url\n"
                "d11-night,instagram,published_verified,2026-12-17T21:30:00+02:00,https://www.instagram.com/reel/Real/\n",
                encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "lacks a selected skill card"):
                syncer.ledger_clips(ledger, platform="instagram")

    def test_search_indexes_every_verified_clip_without_requiring_a_watch_button(self):
        page = '<script type="application/json" id="verified-clip-index">{"youtube":{"yt":"rea"}}</script>'
        posts = {"instagram": [syncer.Clip("superpowers", "https://www.instagram.com/reel/First/"),
                               syncer.Clip("superpowers", "https://www.instagram.com/reel/Second/")]}
        updated, changed = syncer.sync_clip_index(page, posts)
        self.assertIn('"https://www.instagram.com/reel/First/":"superpowers"', updated)
        self.assertIn('"https://www.instagram.com/reel/Second/":"superpowers"', updated)
        self.assertIn('"youtube":{"yt":"rea"}', updated)
        self.assertEqual(changed, ["superpowers"])
        self.assertEqual(syncer.sync_clip_index(updated, posts), (updated, []))
        without_posts, changed = syncer.sync_clip_index(updated, {"instagram": []})
        self.assertIn('"instagram":{}', without_posts)
        self.assertEqual(changed, ["superpowers"])

    def test_duplicate_clip_on_different_skills_is_rejected(self):
        page = '<script type="application/json" id="verified-clip-index">{}</script>'
        url = "https://www.instagram.com/reel/Conflicting/"
        with self.assertRaisesRegex(ValueError, "more than one skill"):
            syncer.sync_clip_index(page, {"instagram": [syncer.Clip("rea", url), syncer.Clip("rea-video", url)]})

    def test_missing_card_is_not_silently_omitted(self):
        with self.assertRaisesRegex(ValueError, "missing from the skills page"):
            syncer.sync("<main></main>", {"deep-agents": "https://www.instagram.com/reel/Real/"})


if __name__ == "__main__":
    unittest.main()
