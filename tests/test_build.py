from __future__ import annotations

from hashlib import md5, sha256
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from scripts import build as site
from scripts import publish_covers


def scene_from(page: str) -> dict:
    data = re.search(r'<script type="application/json" id="living-library-data">(.*?)</script>', page)
    return json.loads(data[1])


class SiteBuildTests(unittest.TestCase):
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
            self.assertEqual(json.loads((output / "cover-objects.json").read_text()), {})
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
                self.assertIn('class="living-library-body is-library-loading"', home)
                library = (output / "library/index.html").read_text(encoding="utf-8")
                self.assertIn('id="rating-filter"', library)
                self.assertIn('id="explicit-warning"', library)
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
                digest = sha256((covers / "example.png").read_bytes()).hexdigest()
                self.assertEqual(json.loads((output / "cover-objects.json").read_text()), {
                    "story-covers/example.png": f"story-covers/example/{digest}.png",
                })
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

    def test_prose_does_not_repeat_matching_title(self) -> None:
        self.assertEqual(site.prose_markup("# A Test Story\n\nThe end.", "A Test Story"), "<p>The end.</p>")

    def test_r2_upload_uses_the_built_manifest_and_reuses_verified_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            images = output / "story-covers"
            images.mkdir()
            data = b"approved cover"
            cover = images / "example.png"
            cover.write_bytes(data)
            (images / "unpublished.png").write_bytes(b"unpublished")
            key = f"story-covers/example/{sha256(data).hexdigest()}.png"
            etag = md5(data, usedforsecurity=False).hexdigest()
            (output / "cover-objects.json").write_text(json.dumps({"story-covers/example.png": key}))
            args = (output, "test-covers", "a" * 32, "test-token")
            with patch.object(publish_covers, "cloudflare", side_effect=[
                {"result": []}, {"result": {"key": key, "etag": etag}},
                {"result": [{"key": key, "etag": f'"{etag}"'}]},
            ]) as request:
                self.assertEqual(publish_covers.publish(*args), (1, 0))
                upload = request.call_args
                self.assertTrue(upload.args[0].endswith(f"/objects/{key}"))
                self.assertEqual(upload.kwargs, {"method": "PUT", "data": data, "content_type": "image/png"})
                self.assertEqual(publish_covers.publish(*args), (0, 1))
                self.assertEqual(request.call_count, 3)
                cover.write_bytes(b"changed after the build")
                with self.assertRaisesRegex(ValueError, "do not match"):
                    publish_covers.publish(*args)
                self.assertEqual(request.call_count, 3)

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
