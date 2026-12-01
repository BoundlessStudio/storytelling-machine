from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import publish_covers, story_cover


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

    def test_directed_prompt_uses_the_selected_passage(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "the-flood.md"
            source.write_text("# Éloïse and the Flood\n\nThe tide climbed the bell tower.\n"
                              "Éloïse rang the bell.\n\nAt dawn, the tower sank.", encoding="utf-8")
            direction = "Frame the bell, the rope under tension, and the rising tide through the opening."
            excerpt = "The tide climbed the bell tower. Éloïse rang the bell."
            result = subprocess.run(
                [sys.executable, story_cover.__file__, source, "--direction", direction, "--excerpt", excerpt],
                check=True, capture_output=True, encoding="utf-8",
            )
            self.assertIn("Title: Éloïse and the Flood", result.stdout)
            self.assertIn(direction, result.stdout)
            self.assertTrue(result.stdout.rstrip().endswith(excerpt))
            self.assertNotIn("At dawn, the tower sank.", result.stdout)

    def test_cover_direction_requires_a_passage_in_the_story(self):
        story = "The river went quiet."
        for direction, excerpt in (("Frame the river.", None), (None, story), ("   ", story)):
            with self.subTest(direction=direction, excerpt=excerpt):
                with self.assertRaisesRegex(ValueError, "--direction and --excerpt together"):
                    story_cover.cover_prompt("The River", story, direction=direction, excerpt=excerpt)
        with self.assertRaisesRegex(ValueError, "directly from the story"):
            story_cover.cover_prompt("The River", story, direction="Frame the river.", excerpt="The river froze.")

    def test_reference_edit_attaches_only_selected_story_art_after_the_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "the-flood" / "story.md"
            references = source.parent / "art" / "references"
            (references / "people").mkdir(parents=True)
            source.write_text("# The Flood\n\nThe keeper held the gate open.", encoding="utf-8")
            draft = STATIC / "book-cover-9x16.png"
            keeper = references / "people" / "keeper.PNG"
            river = references / "river.png"
            for reference in (keeper, river):
                reference.write_bytes(draft.read_bytes())
            (references / "notes.md").write_text("Make the gate a little darker.", encoding="utf-8")
            study = source.parent / "art" / "characters" / "generated-keeper.png"
            study.parent.mkdir()
            study.write_bytes(draft.read_bytes())

            command = [sys.executable, story_cover.__file__, source]
            listing = subprocess.check_output([*command, "--list-references"], encoding="utf-8")
            self.assertEqual(json.loads(listing), ["people/keeper.PNG", "river.png"])

            edit = [*command, "--reference-edit", draft, "--direction", "Frame the keeper at the gate.",
                    "--excerpt", "The keeper held the gate open."]
            output = subprocess.check_output([*edit, "--reference", "people/keeper.PNG", "Keep her silver braid."],
                                             encoding="utf-8")
            job = json.loads(output)
            self.assertEqual(job["referenced_image_paths"], [str(draft.resolve()), str(keeper.resolve())])
            self.assertIn("Image 2 is an original prompt attachment. Keep her silver braid.", job["prompt"])
            self.assertTrue(job["prompt"].endswith("The keeper held the gate open."))
            self.assertFalse(job["transparent_background"])

            rejected = subprocess.run([*edit, "--reference", str(study), "Use this instead."],
                                      capture_output=True, encoding="utf-8")
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("must be listed by --list-references for this story", rejected.stderr)

            review = story_cover.review_packet(draft.read_bytes())
            review["visual"].update(dict.fromkeys(story_cover.VISUAL_FIELDS, "Observed."),
                                   verdict="pass", visibleTitle="The Flood")
            review_path = root / "review.json"
            review_path.write_text(json.dumps(review), encoding="utf-8")
            output = subprocess.check_output([*command, "--review-story", draft, "--review", review_path],
                                             encoding="utf-8")
            review = json.loads(output)
            section = review["story"]
            section.update(verdict="pass", excerpt="The keeper held the gate open.", fidelity="The gate is open.")
            edition = {key: section[key] for key in ("slug", "title", "sourceSha256")}
            with self.assertRaisesRegex(ValueError, "referenceFidelity"):
                story_cover.check_story_review(review, edition, source.read_text(encoding="utf-8"))
            section["referenceFidelity"] = "people/keeper.PNG supplies the visible silver braid."
            story_cover.check_story_review(review, edition, source.read_text(encoding="utf-8"))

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

    def test_review_checks_the_image_before_the_story_and_gates_saving(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "the-flood.md"
            story = "# The Flood\n\nThe tide climbed the stair."
            source.write_text(story, encoding="utf-8")
            original = STATIC / "book-cover-9x16.png"
            other_image = STATIC / "book-back-cover-9x16.png"
            review_file = root / "review.json"
            covers = root / "covers"
            catalog = root / "content" / "catalog.json"
            catalog.parent.mkdir()
            entry = {"slug": "the-flood", "title": "The Flood", "body": story, "cover": "previous-cover"}
            snapshot = {"schemaVersion": 4, "stories": [entry]}
            catalog.write_text(json.dumps(snapshot), encoding="utf-8")

            def run(*args):
                argv = ["story_cover.py", str(source), *map(str, args)]
                with patch.object(sys, "argv", argv), patch.multiple(story_cover, COVERS=covers, CATALOG=catalog):
                    with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()):
                        story_cover.main()
                        return output.getvalue().strip()

            def record(packet):
                review_file.write_text(json.dumps(packet), encoding="utf-8")

            with self.assertRaises(SystemExit):
                run("--save", original)
            review = json.loads(run("--review-image", original))
            self.assertEqual(set(review), {"imageSha256", "size", "visual"})
            review["visual"]["verdict"] = "revise"
            record(review)
            with self.assertRaisesRegex(ValueError, "passing visual review"):
                run("--review-story", original, "--review", review_file)

            review["visual"]["verdict"] = "pass"
            record(review)
            with self.assertRaisesRegex(ValueError, "thumbnail"):
                run("--review-story", original, "--review", review_file)
            review["visual"].update(thumbnail="Water on the stairs.", space="The treads lead to a landing.",
                                    physical="A figure grips the rail.", finish="The cover reads clearly.",
                                    visibleTitle="The Floor")
            record(review)
            with self.assertRaisesRegex(ValueError, "title on the cover"):
                run("--review-story", original, "--review", review_file)

            review["visual"]["visibleTitle"] = "The\nFlood"
            record(review)
            complete = json.loads(run("--review-story", original, "--review", review_file))
            record(complete)
            with self.assertRaisesRegex(ValueError, "passing story review"):
                run("--save", original, "--review", review_file)
            with patch.object(story_cover, "upload_cover") as upload:
                with self.assertRaisesRegex(ValueError, "passing story review"):
                    run("--publish", original, "--review", review_file)
                upload.assert_not_called()
            complete["story"].update(verdict="pass", excerpt="The tide fell.",
                                     fidelity="The water has reached the stairs.", creativeChoices="Add a handrail.")
            record(complete)
            with self.assertRaisesRegex(ValueError, "review excerpt"):
                run("--save", original, "--review", review_file)

            complete["story"]["excerpt"] = "The tide climbed the stair."
            record(complete)
            with self.assertRaisesRegex(ValueError, "match this cover image"):
                run("--save", other_image, "--review", review_file)
            source.write_text(story + " The water kept rising.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "current story and title"):
                run("--save", original, "--review", review_file)
            self.assertFalse(covers.exists())
            source.write_text(story, encoding="utf-8")
            destination = Path(run("--save", original, "--review", review_file))
            self.assertEqual(destination.read_bytes(), original.read_bytes())

            with patch.object(story_cover, "upload_cover", side_effect=OSError("Upload failed")):
                with self.assertRaisesRegex(OSError, "Upload failed"):
                    run("--publish", original, "--review", review_file)
            self.assertEqual(json.loads(catalog.read_text()), snapshot)

            image = original.read_bytes()
            url = "https://art.rgbknights.com/story-covers/the-flood." + sha256(image).hexdigest() + ".png"

            def verify_upload(slug, data):
                self.assertEqual((slug, data), ("the-flood", image))
                self.assertEqual(json.loads(catalog.read_text()), snapshot)
                return url

            with patch.object(story_cover, "upload_cover", side_effect=verify_upload):
                self.assertEqual(run("--publish", original, "--review", review_file), url)
            self.assertEqual(json.loads(catalog.read_text()), snapshot | {"stories": [entry | {"cover": url}]})

    def test_r2_checks_the_bucket_then_verifies_the_public_object(self):
        image = b"approved image"
        digest = sha256(image).hexdigest()
        key = f"story-covers/example.{digest}.png"
        url = f"https://art.rgbknights.com/{key}"
        env = {"CLOUDFLARE_ACCOUNT_ID": "a" * 32, "CLOUDFLARE_R2_API_TOKEN": "r2-test-token"}
        with patch.dict("os.environ", env), patch.object(publish_covers, "cloudflare", side_effect=[
            {"domain": "art.rgbknights.com", "enabled": True}, {"key": key},
        ]) as request, patch.object(publish_covers, "verify_cover") as verify:
            self.assertEqual(publish_covers.upload_cover("example", image), url)
            self.assertTrue(request.call_args_list[0].args[0].endswith(
                "/r2/buckets/story-computing-machine/domains/custom/art.rgbknights.com"
            ))
            self.assertTrue(request.call_args_list[1].args[0].endswith("/objects/" + key))
            self.assertEqual(request.call_args_list[1].kwargs["png"], image)
            verify.assert_called_once_with(url, digest)

    def test_local_cover_upload_selects_rgbknights_from_the_named_profile(self):
        image = b"approved image"
        key = f"story-covers/example.{sha256(image).hexdigest()}.png"
        account = "b" * 32
        payload = json.dumps({"type": "oauth", "token": "profile-test-token"})
        accounts = [{"name": "Robyn", "id": "a" * 32}, {"name": "RGBKnights", "id": account}]
        with patch.dict("os.environ", {"CLOUDFLARE_API_TOKEN": "worker-token"}, clear=True), \
             patch.object(Path, "is_file", return_value=True), \
             patch.object(publish_covers.subprocess, "run", return_value=subprocess.CompletedProcess(
                 [], 0, stdout=payload)) as auth, \
             patch.object(publish_covers, "cloudflare", side_effect=[
                accounts, {"domain": "art.rgbknights.com", "enabled": True}, {"key": key},
             ]) as request, patch.object(publish_covers, "verify_cover"):
            self.assertEqual(publish_covers.upload_cover("example", image), f"https://art.rgbknights.com/{key}")
        self.assertEqual(auth.call_args.args[0][-3:], ["--profile", "rgbknights-story-covers", "--json"])
        self.assertNotIn("CLOUDFLARE_API_TOKEN", auth.call_args.kwargs["env"])
        self.assertIn(f"/accounts/{account}/r2/", request.call_args_list[-1].args[0])
        self.assertEqual(request.call_args_list[-1].args[1], "profile-test-token")
