---
name: story-covers
description: Make one illustrated front cover and review its visual quality before checking story accuracy.
---

# Story covers

1. Read the full story, the original prompt if available, and any later art direction. Choose one moment or visual idea that invites a reader into the story while leaving its resolution for them. Copy a supporting passage. Run `python scripts/story_cover.py SOURCE --list-references` to locate the original images supplied with that story's prompt in its current `art/references/` directory. Use only those originals as visual references. Choose images with a visible feature that belongs in the scene, such as a character's silhouette, a place's materials, or its light and mood. Compare each choice with the current prose and later art direction. If there are no applicable prompt images, use the story and prompt text to guide the cover.
2. Plan the cover around a clear focal subject, a visible action or tension, and a distinctive story detail. Establish where people stand and how the action fits into the space. Move or simplify incidental details when that helps the picture. Give the exact title a quiet place in the composition.
3. Run `python scripts/story_cover.py SOURCE --direction "Cover description" --excerpt "Verbatim story passage"` from the site repository. Send that prompt to the built-in image generator for one opaque portrait with the title drawn into the image. Keep attempts in the generator cache or in a run folder under the Git-ignored `.cache/cover-tests/` directory. Put local prompts, review records, and preview sheets in that run folder. During iteration, report progress with text and use file paths for internal inspection. Display the accepted cover to the user once, after saving it.
4. Start the visual review with `python scripts/story_cover.py SOURCE --review-image CANDIDATE.png`. Save the returned JSON in the run folder. Review the actual candidate at card size with the title covered, then at full size. Judge the artwork on its own before comparing it with the prose. Record observations and the verdict in the visual section. A candidate marked for revision returns to generation. [Cover review guide](references/review.md)
5. Open the story review with `python scripts/story_cover.py SOURCE --review-story CANDIDATE.png --review REVIEW.json`. This checks the visual pass and the visible title before returning the story section. Compare the same image with the complete story and the author's art direction. Cite the passage and record any purposeful liberties. For stories with original prompt images, use `referenceFidelity` to name the attached originals and the features you can see in the final cover. Record any choice to omit conflicting details from a prompt image. Obtain both reviews on the new image after an edit.
6. Run `python scripts/story_cover.py SOURCE --publish CANDIDATE.png --review REVIEW.json`. The command checks both reviews, uploads the exact PNG to the RGBKnights `story-computing-machine` R2 bucket, and verifies the bytes at the public URL. It then writes the URL to the matching story revision in `content/catalog.json` and prints it. For a story outside the catalog, use that URL when you add the story. Use `--save` in place of `--publish` for a local copy. Supply `--title "Exact title"` for a standalone story without an index entry or heading.
7. Stage the catalog update and verify the cover on the published library card, story reader, and reading desk.

## Attach original prompt art

Use the cover draft as the edit target. Prepare a built-in edit with the original prompt images selected in step 1. Repeat `--reference` for each selected original, in the order you want it attached. Use the names printed by `--list-references`.

```powershell
python scripts/story_cover.py SOURCE --reference-edit DRAFT.png --direction "Show the keeper holding the gate open" --excerpt "She held the gate open." --reference keeper.png "Carry over her square green coat and silver braid."
```

Save the returned JSON with the cover run and pass it directly to the built-in image generator. In `referenced_image_paths`, the draft is the first input and serves as the edit target. Every additional image must be an original attachment from this story's prompt. Keep the setting, action, and relationships from the current story. Use the visual features named in your instructions. Take the edited image through both reviews.
