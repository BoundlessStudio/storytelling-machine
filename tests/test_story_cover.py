from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import story_cover


STATIC = Path(story_cover.__file__).resolve().parents[1] / "static"


class StoryCoverTests(unittest.TestCase):
    def test_prompt_uses_the_index_title_and_complete_story(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp)
            source = library / "paper-moon" / "story.md"
            source.parent.mkdir()
            body = "The moon fell into the pond.\n\nThe child folded it up."
            source.write_text(body, encoding="utf-8")
            (library / "INDEX.md").write_text("| [A Paper Moon?](paper-moon/story.md) | A child… |\n", encoding="utf-8")
            result = subprocess.run([sys.executable, story_cover.__file__, source], check=True,
                                    capture_output=True, encoding="utf-8")
            self.assertIn("Title: A Paper Moon?", result.stdout)
            self.assertTrue(result.stdout.strip().endswith(body))
            self.assertEqual(list(source.parent.iterdir()), [source])
            (library / "INDEX.md").unlink()
            with self.assertRaisesRegex(ValueError, "exact story title"):
                story_cover.read_story(source)
            self.assertEqual(story_cover.read_story(source, "Moonlight")[1], "Moonlight")

    def test_saving_twice_replaces_one_portrait_and_invalid_input_preserves_it(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(story_cover, "COVERS", Path(tmp)):
            original = STATIC / "book-cover-9x16.png"
            replacement = STATIC / "book-back-cover-9x16.png"
            destination = story_cover.save_cover("one-story", original)
            self.assertEqual(destination.read_bytes(), original.read_bytes())
            self.assertEqual(story_cover.save_cover("one-story", replacement), destination)
            with self.assertRaisesRegex(ValueError, "portrait"):
                story_cover.save_cover("one-story", STATIC / "favicon-32.png")
            self.assertEqual(destination.read_bytes(), replacement.read_bytes())
            self.assertEqual(list(Path(tmp).iterdir()), [Path(tmp) / "one-story.png"])
