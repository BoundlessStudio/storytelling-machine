---
name: story-covers
description: Generate one portrait book cover directly from a requested story and its exact title.
---

# Story covers

Run `python scripts/story_cover.py SOURCE` from the website repository. Use the writing library’s story Markdown file as the source. The command prints the exact title and complete story in a single image prompt. For a standalone story with no title in an index or heading, supply `--title "Exact title"` on both commands.

Send that prompt to the image generator for one opaque portrait image. Let the generator draw both the illustration and the title. Use the story itself as the visual source.

Save the returned PNG with `python scripts/story_cover.py SOURCE --save IMAGE.png`. The story has one cover at `static/story-covers/<slug>.png`. Generating it again replaces that file. Return the cover to the user.
