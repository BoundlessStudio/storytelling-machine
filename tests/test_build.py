from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from PIL import Image

from scripts import build as site


def scene_from(page: str) -> dict:
    data = re.search(r'<script type="application/json" id="living-library-data">(.*?)</script>', page)
    return json.loads(data[1])


class SiteBuildTests(unittest.TestCase):
    def test_library_lists_newest_story_dates_first(self) -> None:
        stories = [
            {"slug": slug, "title": slug, "created": created, "createdAt": timestamp,
             "rating": "General", "prompt": "Look closely."}
            for slug, created, timestamp in (
                ("older", "2026-01-01", "2026-02-01T10:00:00Z"),
                ("earlier", "2026-01-02", "2026-01-02T13:00:00Z"),
                ("later", "2026-01-02", "2026-01-02T09:30:00-05:00"),
                ("same-time", "2026-01-02", "2026-01-02T14:30:00Z"),
                ("no-offset", "2026-01-02", "2026-01-02T13:30:00"),
            )
        ]
        covers = {story["slug"]: "" for story in stories}
        page = site.build_index(stories, covers, "/", "https://example.org", cover_count=0)
        self.assertEqual(re.findall(r'<h2><a href="/stories/([^/]+)/">', page),
                         ["later", "same-time", "no-offset", "earlier", "older"])

    def test_catalog_uses_original_prompt_dates(self) -> None:
        catalog = {story["slug"]: story for story in site.read_json("catalog.json")["stories"]}
        expected = [
            ("for-the-other-thing", "2026-11-23"),
            ("midnight-noodle-truck", "2026-11-22"),
            ("the-box-at-the-hangar", "2026-11-20"),
            ("three-heartbeats", "2026-10-29"),
            ("a-beginner-of-considerable-age", "2026-09-20"),
            ("there-goes-your-name", "2026-08-06"),
            ("daughter-of-the-sun", "2026-07-22"),
            ("realms", "2026-07-22"),
            ("the-bag-with-the-clip", "2022-12-31"),
            ("the-good-trousers", "2022-12-01"),
            ("a-pocket-i-can-sit-on", "2022-12-01"),
            ("a-hat-for-each-ear", "2013-10-22"),
        ]
        stories = [catalog[slug] for slug, _ in reversed(expected)]
        ordered = site.stories_in_library_order(stories)
        self.assertEqual([(s["slug"], site.library_date(s)[1]) for s in ordered], expected)
        reddit_story = catalog["the-bag-with-the-clip"]
        self.assertIn("Prompt posted 2022-12-31", site.story_card(reddit_story, "", "/"))
        archived_story = catalog["daughter-of-the-sun"]
        self.assertIn("Prompt recorded 2026-07-22", site.story_card(archived_story, "", "/"))
        reader = site.build_story(archived_story, [archived_story], {archived_story["slug"]: ""},
                                  "/", "https://example.org", cover_count=0)
        self.assertIn("Written 2026-06-23", reader)
        self.assertIn("Prompt recorded 2026-07-22", reader)

    def test_remade_stories_keep_their_original_writing_prompts(self) -> None:
        catalog = {story["slug"]: story for story in site.read_json("catalog.json")["stories"]}
        originals = {
            "the-sky-remembers-us": (
                "Long ago, the Earth was part of the greater magical universe, but were cut off due to a cosmic war, "
                "leaving them magicless. Recently, the magical universe has started to take action in restoring "
                "the Earth back to its former glory, much to the dismay of the government."
            ),
            "the-witchknights-measure": (
                "witchknights are not only master mages, but are also the most capable warriors. "
                "When one chose you to become their apprentice you were confused; You trained to be a healer. "
                "Apparently that's why they did."
            ),
        }
        for slug, prompt in originals.items():
            with self.subTest(slug=slug):
                self.assertEqual(catalog[slug]["prompt"], prompt)
                self.assertEqual(catalog[slug]["promptSource"]["recordedAt"], "2026-08-03")

    def test_empty_build_removes_retired_pages_and_assets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "site"
            obsolete = ["stories/retired/index.html", "stories/retired.html", "story-covers/retired.webp",
                        "panorama/atlas.webp", "media-source.json", "art.json", "art/retired.jpg"]
            for name in obsolete:
                path = output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("Previous publication")
            (output / "art/index.html").write_text("Previous gallery")
            # A legacy snapshot alongside the active catalogs cannot repopulate the site.
            content = root / "content"
            content.mkdir()
            (content / "catalog.json").write_text('{"stories":[]}')
            (content / "art.json").write_text('[]')
            (content / "media-index.json").write_text('{"assets":[{"path":"retired.jpg"}]}')
            with patch.object(site, "CONTENT", content), patch("socket.socket.connect", side_effect=AssertionError):
                site.build(output, "/books/", "https://example.org")

            for name in obsolete:
                self.assertFalse((output / name).exists(), name)
            for name in ("cover-feed.json", "guide-catalog.json"):
                self.assertEqual(json.loads((output / name).read_text()), [])
            home = (output / "index.html").read_text(encoding="utf-8")
            self.assertEqual(scene_from(home), {"base": "/books/", "total": 0, "stories": []})
            self.assertIn('id="ll-canvas"', home)
            self.assertIn("The library is empty.", home)
            for retired in ("ll-loading", "ll-fallback-cover", "art.rgbknights.com", "ll-desk-content"):
                self.assertNotIn(retired, home)
            for name in ("index.html", "library/index.html", "404.html"):
                page = (output / name).read_text(encoding="utf-8")
                self.assertIn("0 stories · 0 covers", page)
                self.assertIn('href="/books/library/"', page)
                self.assertNotIn('href="/books/art/', page)
                self.assertIn("data-theme-toggle", page)
                self.assertNotIn('src=""', page)
            for name in ("art/index.html", "characters.html", "landscapes.html", "interiors.html"):
                redirect = (output / name).read_text(encoding="utf-8")
                self.assertIn('content="0;url=/books/library/"', redirect)
                self.assertIn('href="/books/library/"', redirect)
                self.assertNotIn("Previous gallery", redirect)
            urls = [loc.text for loc in ElementTree.parse(output / "sitemap.xml").iterfind(".//{*}loc")]
            self.assertEqual(urls, ["https://example.org/books/" + p for p in ("", "library/")])

    def test_local_publication_keeps_reader_library_and_scene_in_sync(self) -> None:
        story = {"slug": "example", "title": "A Test Story", "rating": "General", "canon": False,
                 "prompt": "Look <closely>.", "body": "# A Test Story\n\nThe end.", "created": "2026-01-01",
                 "createdAt": "2026-01-01T12:00:00Z"}
        cover = {"slug": "example", "type": "Covers", "id": "cover", "title": "Cover", "alt": "Cover",
                 "thumbnail": "/test/textures/gallery-thumb.webp", "full": "https://example.org/cover.jpg"}
        records = {"catalog.json": {"stories": [story]}, "art.json": [cover, {**cover, "slug": "unpublished"}],
                   "panorama.json": {"atlas": {"src": "textures/atlas.webp", "cols": 1, "rows": 1,
                                               "tiles": [["example", "cover"]]}},
                   "story-locations.json": {"covers": {"example": "textures/cover.webp"},
                                            "locations": {"example": {"src": "textures/setting.webp", "title": "Garden"}}}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "site"
            # Use the real site shell and vendor files, and test-only illustration bytes.
            static = root / "static"
            shutil.copytree(site.STATIC, static)
            (static / "textures").mkdir()
            for name in ("atlas", "cover", "setting", "retired", "gallery-thumb"):
                (static / "textures" / (name + ".webp")).write_bytes(name.encode())
            with patch.object(site, "STATIC", static), patch.object(site, "read_json", side_effect=records.__getitem__):
                site.build(output, "/test/", "https://example.org")
                home = (output / "index.html").read_text(encoding="utf-8")
                for control in ("ll-prompt", "ll-references", "ll-scroll-hint", "ll-read"):
                    self.assertIn(f'id="{control}"', home)
                self.assertNotIn("ll-art-link", home)
                self.assertIn('<p class="ll-story-meta">Original fiction</p>', home)
                self.assertIn('class="living-library-body is-library-loading"', home)
                library = (output / "library/index.html").read_text(encoding="utf-8")
                self.assertNotIn('id="rating-filter"', library)
                self.assertNotIn('id="explicit-warning"', library)
                self.assertIn('id="story-search"', library)
                self.assertIn('aria-live="polite">1 story</p>', library)
                self.assertIn('data-theme-toggle', library)
                scene = scene_from(home)
                self.assertEqual(scene["stories"][0]["references"][0]["slug"], "example")
                self.assertNotIn("art", scene["stories"][0])
                self.assertEqual(scene["atlasSrc"], "/test/textures/atlas.webp")
                self.assertEqual(sorted(p.name for p in (output / "textures").iterdir()),
                                 ["atlas.webp", "cover.webp", "setting.webp"])
                reader = (output / "stories/example/index.html").read_text(encoding="utf-8")
                self.assertIn("Look &lt;closely&gt;.", reader)
                self.assertIn('content="article"', reader)
                self.assertIn('content="https://example.org/cover.jpg"', reader)
                self.assertIn('src="https://example.org/cover.jpg"', reader)
                for page in (home, library, reader):
                    self.assertIn("1 story · 1 cover", page)
                    self.assertNotIn('href="/test/art/', page)
                for page in (library, reader):
                    self.assertIn('<p class="eyebrow">Written 2026-01-01</p>', page)
                    self.assertNotIn(story["rating"], page)
                self.assertTrue((output / "stories/example.html").is_file())
                self.assertFalse((output / "art.json").exists())
                self.assertEqual(json.loads((output / "guide-catalog.json").read_text())[0]["body"], story["body"])

                records["art.json"] = []
                records["panorama.json"] = {"atlas": None}
                site.build(output, "/test/", "https://example.org")
                self.assertTrue((output / "stories/example/index.html").exists())
                self.assertNotIn('src=""', (output / "stories/example/index.html").read_text(encoding="utf-8"))
                self.assertFalse((output / "textures").exists())

                # A single local cover supplies every public view; drafts stay outside the build.
                covers = static / "story-covers"
                covers.mkdir(exist_ok=True)
                for slug in ("example", "unpublished"):
                    shutil.copy2(static / "book-cover-9x16.png", covers / f"{slug}.png")
                records["art.json"] = [cover, {**cover, "type": "Characters", "id": "old-sheet"}]
                del records["story-locations.json"]
                site.build(output, "/test/", "https://example.org")
                url = "/test/story-covers/example.png"
                self.assertFalse((output / "art.json").exists())
                self.assertEqual([p.name for p in (output / "story-covers").iterdir()], ["example.png"])
                scene = scene_from((output / "index.html").read_text(encoding="utf-8"))
                self.assertEqual(scene["stories"][0]["cover"], url)
                self.assertEqual(scene["stories"][0]["references"], [])
                self.assertIn(f'src="{url}"', (output / "library/index.html").read_text(encoding="utf-8"))
                reader = (output / "stories/example/index.html").read_text(encoding="utf-8")
                self.assertIn(f'content="https://example.org{url}"', reader)
                self.assertIn(f'src="{url}"', reader)
                self.assertIn('content="0;url=/test/library/"', (output / "art/index.html").read_text(encoding="utf-8"))
                for feed in ("cover-feed.json", "guide-catalog.json"):
                    self.assertEqual(json.loads((output / feed).read_text())[0]["cover"], url)

                # A verified catalog URL takes priority over the existing local PNG.
                digest = sha256((covers / "example.png").read_bytes()).hexdigest()
                key = f"story-covers/example.{digest}.png"
                r2_url = "https://art.rgbknights.com/" + key
                story["cover"] = r2_url
                site.build(output, "/test/", "https://example.org")
                self.assertFalse((output / "story-covers").exists())
                scene = scene_from((output / "index.html").read_text(encoding="utf-8"))
                self.assertEqual(scene["stories"][0]["cover"], "/api/" + key)
                self.assertEqual(scene["atlasSrc"], "/api/" + key)
                for page in ("library/index.html", "stories/example/index.html"):
                    self.assertIn(f'src="{r2_url}"', (output / page).read_text(encoding="utf-8"))
                for feed in ("cover-feed.json", "guide-catalog.json"):
                    self.assertEqual(json.loads((output / feed).read_text())[0]["cover"], r2_url)

    def test_swarm_atlas_uses_the_current_cover_for_each_book(self) -> None:
        def png(color: str) -> bytes:
            buffer = BytesIO()
            Image.new("RGB", (18, 32), color).save(buffer, format="PNG")
            return buffer.getvalue()

        red, green = png("red"), png("lime")
        story = {"rating": "General", "canon": False, "prompt": "Look closely.", "body": "The end.",
                 "created": "2026-01-01", "createdAt": "2026-01-01T12:00:00Z"}
        rows = []
        for slug, data in (("first", red), ("second", green)):
            digest = sha256(data).hexdigest()
            rows.append(story | {"slug": slug, "title": slug.title(),
                                 "cover": f"https://art.rgbknights.com/story-covers/{slug}.{digest}.png"})
        records = {"catalog.json": {"stories": rows}, "art.json": [], "panorama.json": {"atlas": None}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            static = root / "static"
            output = root / "site"
            shutil.copytree(site.STATIC, static, ignore=shutil.ignore_patterns("story-covers"))
            covers = static / "story-covers"
            covers.mkdir()
            (covers / "first.png").write_bytes(png("blue"))
            (covers / "second.png").write_bytes(green)
            with patch.object(site, "STATIC", static), patch.object(site, "read_json", side_effect=records.__getitem__):
                with patch.object(site, "verify_cover", return_value=red) as fetch:
                    site.build(output, "/", "https://example.org")
                fetch.assert_called_once_with(rows[0]["cover"], sha256(red).hexdigest())
                scene = scene_from((output / "index.html").read_text(encoding="utf-8"))
                self.assertEqual([(book["slug"], book["slot"]) for book in scene["stories"]],
                                 [("first", 0), ("second", 1)])
                self.assertEqual(scene["atlas"], {"cols": 2, "rows": 1})
                with Image.open(output / scene["atlasSrc"].lstrip("/")) as atlas:
                    left = atlas.getpixel((atlas.width // 4, atlas.height // 2))
                    right = atlas.getpixel((atlas.width * 3 // 4, atlas.height // 2))
                    self.assertGreater(left[0], 240)
                    self.assertLess(left[2], 10)
                    self.assertGreater(right[1], 240)

                with patch.object(site, "verify_cover", side_effect=AssertionError("Offline cover request")):
                    site.build(output, "/", "https://example.org", offline=True)
                offline = scene_from((output / "index.html").read_text(encoding="utf-8"))
                with Image.open(output / offline["atlasSrc"].lstrip("/")) as atlas:
                    self.assertEqual(atlas.getpixel((atlas.width // 4, atlas.height // 2))[3], 0)
                    self.assertGreater(atlas.getpixel((atlas.width * 3 // 4, atlas.height // 2))[1], 240)

    def test_prose_does_not_repeat_matching_title(self) -> None:
        self.assertEqual(site.prose_markup("# A Test Story\n\nThe end.", "A Test Story"), "<p>The end.</p>")
        self.assertEqual(site.prose_markup("# A TEST STORY\n\nThe end.", "A Test Story"), "<p>The end.</p>")

    def test_output_cannot_replace_the_source_catalogs(self) -> None:
        with self.assertRaisesRegex(ValueError, "overlaps website source"):
            site.build(site.CONTENT, "/", "https://example.org")

    def test_cover_and_skill_sources_are_protected_before_building(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            with patch.object(site, "ROOT", root), patch.object(site, "STATIC", root / "static"), patch.object(site, "render_site") as render:
                for name in ("static", "static/story-covers", ".agents", ".agents/skills"):
                    target = root / name
                    target.mkdir(parents=True)
                    original = target / "source.txt"
                    original.write_text("source")
                    with self.assertRaisesRegex(ValueError, "overlaps website source"):
                        site.build(target, "/", "https://example.org")
                    self.assertEqual(original.read_text(), "source")
                render.assert_not_called()

    def test_failed_render_or_swap_preserves_the_previous_edition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "site"
            output.mkdir()
            published = output / "index.html"
            published.write_text("previous edition")
            with patch.object(site, "library_scene_data", side_effect=ValueError("Incomplete atlas")):
                with self.assertRaisesRegex(ValueError, "Incomplete atlas"):
                    site.build(output, "/", "https://example.org")
            self.assertEqual(published.read_text(), "previous edition")

            rename = Path.rename
            def fail_promotion(path, target):
                if path.name == "next" and target == output:
                    raise OSError("Destination locked")
                return rename(path, target)
            with patch.object(Path, "rename", fail_promotion):
                with self.assertRaisesRegex(OSError, "Destination locked"):
                    site.build(output, "/", "https://example.org")
            self.assertEqual(published.read_text(), "previous edition")
            self.assertEqual(list(output.parent.iterdir()), [output])


if __name__ == "__main__":
    unittest.main()
