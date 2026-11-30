---
name: story-covers
description: Make one illustrated front cover and review its visual quality before checking story accuracy.
---

# Story covers

1. Read the full story, the original prompt if available, and any later art direction. Choose one moment or visual idea that invites a reader into the story while leaving its resolution for them. Copy a supporting passage. Inspect any existing reference you intend to use and specify what it contributes.
2. Plan the cover around a clear focal subject, a visible action or tension, and a distinctive story detail. Establish where people stand and how the action fits into the space. Move or simplify incidental details when that helps the picture. Give the exact title a quiet place in the composition.
3. Run `python scripts/story_cover.py SOURCE --direction "Cover description" --excerpt "Verbatim story passage"` from the site repository. Send that prompt to the built-in image generator for one opaque portrait with the title drawn into the image. Keep attempts in the generator cache or in a run folder under the Git-ignored `.cache/cover-tests/` directory. Put local prompts, review records, and preview sheets in that run folder. During iteration, report progress with text and use file paths for internal inspection. Display the accepted cover to the user once, after saving it.
4. Start the visual review with `python scripts/story_cover.py SOURCE --review-image CANDIDATE.png`. Save the returned JSON in the run folder. Review the actual candidate at card size with the title covered, then at full size. Judge the artwork on its own before comparing it with the prose. Record observations and the verdict in the visual section. A candidate marked for revision returns to generation. [Cover review guide](references/review.md)
5. Open the story review with `python scripts/story_cover.py SOURCE --review-story CANDIDATE.png --review REVIEW.json`. This checks the visual pass and the visible title before returning the story section. Use the returned record to check the same image against the complete story and the author's art direction. Cite the passage and record any purposeful liberties. Obtain both reviews on the new image after an edit.
6. Save with `python scripts/story_cover.py SOURCE --save CANDIDATE.png --review REVIEW.json`. This saves the reviewed image to `static/story-covers/<slug>.png`. An accepted replacement uses the same path. For a standalone story without an index entry or heading, supply `--title "Exact title"` on commands that read the story.

For a cover commit, stage each approved `static/story-covers/<slug>.png` by path.
