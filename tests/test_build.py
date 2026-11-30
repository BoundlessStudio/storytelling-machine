from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from scripts import build as site


def scene_from(page: str) -> dict:
    data = re.search(r'<script type="application/json" id="living-library-data">(.*?)</script>', page)
    return json.loads(data[1])


class SiteBuildTests(unittest.TestCase):
    def test_empty_build_removes_retired_pages_and_assets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "site"
            obsolete = ["stories/retired/index.html", "stories/retired.html", "story-covers/retired.webp",
                        "panorama/atlas.webp", "media-source.json"]
            for name in obsolete:
                path = output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("Previous publication")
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
            for name in ["cover-feed.json", "guide-catalog.json", "art.json"]:
                self.assertEqual(json.loads((output / name).read_text()), [])
            home = (output / "index.html").read_text(encoding="utf-8")
            self.assertEqual(scene_from(home), {"base": "/books/", "total": 0, "stories": []})
            self.assertIn('id="ll-canvas"', home)
            self.assertIn("The library is empty.", home)
            for retired in ("ll-loading", "ll-fallback-cover", "art.rgbknights.com", "ll-desk-content"):
                self.assertNotIn(retired, home)
            for name in ("index.html", "library/index.html", "art/index.html", "404.html"):
                page = (output / name).read_text(encoding="utf-8")
                self.assertIn("0 stories · 0 artworks", page)
                self.assertIn('href="/books/library/"', page)
                self.assertIn("data-theme-toggle", page)
                self.assertNotIn('src=""', page)
            urls = [loc.text for loc in ElementTree.parse(output / "sitemap.xml").iterfind(".//{*}loc")]
            self.assertEqual(urls, ["https://example.org/books/" + p for p in ("", "library/", "art/")])

    def test_local_publication_keeps_reader_gallery_and_scene_in_sync(self) -> None:
        story = {"slug": "example", "title": "A Test Story", "rating": "General", "canon": False,
                 "prompt": "Look <closely>.", "body": "# A Test Story\n\nThe end.", "created": "2026-01-01",
                 "createdAt": "2026-01-01T12:00:00Z"}
        cover = {"slug": "example", "type": "Covers", "id": "cover", "title": "Cover", "alt": "Cover",
                 "thumbnail": "https://example.org/thumb.jpg", "full": "https://example.org/cover.jpg"}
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
            for name in ("atlas", "cover", "setting", "retired"):
                (static / "textures" / (name + ".webp")).write_bytes(name.encode())
            with patch.object(site, "STATIC", static), patch.object(site, "read_json", side_effect=records.__getitem__):
                site.build(output, "/test/", "https://example.org")
                home = (output / "index.html").read_text(encoding="utf-8")
                for control in ("ll-prompt", "ll-references", "ll-scroll-hint", "ll-read"):
                    self.assertIn(f'id="{control}"', home)
                self.assertIn('class="living-library-body is-library-loading"', home)
                library = (output / "library/index.html").read_text(encoding="utf-8")
                self.assertIn('id="rating-filter"', library)
                self.assertIn('id="explicit-warning"', library)
                self.assertIn('data-theme-toggle', library)
                scene = scene_from(home)
                self.assertEqual(scene["stories"][0]["references"][0]["slug"], "example")
                self.assertEqual(scene["atlasSrc"], "/test/textures/atlas.webp")
                self.assertEqual(sorted(p.name for p in (output / "textures").iterdir()),
                                 ["atlas.webp", "cover.webp", "setting.webp"])
                reader = (output / "stories/example/index.html").read_text(encoding="utf-8")
                self.assertIn("Look &lt;closely&gt;.", reader)
                self.assertIn('content="article"', reader)
                self.assertIn('content="https://example.org/cover.jpg"', reader)
                self.assertIn('type=Locations', (output / "landscapes.html").read_text(encoding="utf-8"))
                self.assertIn('src="https://example.org/cover.jpg"', reader)
                self.assertTrue((output / "stories/example.html").is_file())
                gallery = json.loads((output / "art.json").read_text())
                self.assertEqual([item["reader"] for item in gallery], ["/test/stories/example/"])
                self.assertEqual(json.loads((output / "guide-catalog.json").read_text())[0]["body"], story["body"])

                records["art.json"] = []
                records["panorama.json"] = {"atlas": None}
                site.build(output, "/test/", "https://example.org")
                self.assertTrue((output / "stories/example/index.html").exists())
                self.assertNotIn('src=""', (output / "stories/example/index.html").read_text(encoding="utf-8"))
                self.assertFalse((output / "textures").exists())

    def test_prose_does_not_repeat_matching_title(self) -> None:
        self.assertEqual(site.prose_markup("# A Test Story\n\nThe end.", "A Test Story"), "<p>The end.</p>")

    def test_output_cannot_replace_the_source_catalogs(self) -> None:
        with self.assertRaisesRegex(ValueError, "overlaps website source"):
            site.build(site.CONTENT, "/", "https://example.org")


if __name__ == "__main__":
    unittest.main()
