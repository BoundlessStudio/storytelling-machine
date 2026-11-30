# Review one cover

Use the actual candidate image for both reviews. Write the visual verdict before opening the prose or the illustration brief. Give the visual reviewer the image alone when the roles can be separated.

## 1. Visual quality

| Record | What to inspect |
| --- | --- |
| `thumbnail` | Cover the title and look at the image at library-card size. Say where your eye goes first and what you see happening. Look for a clear relationship, gesture, change, or tension. Check the composition in the intended 9:16 frame. |
| `space` | At full size, follow the eye level and the large surfaces. Trace the route a person or vehicle would take. Check that steps meet a usable landing, doors open onto a walkable surface, and rails, bars, curbs, and walls meet where the drawing says they do. Compare repeated features at the same depth and check their size against people. |
| `physical` | Trace the contact and weight in the main action. Check hands, posture, what a prop rests on, and where straps, hinges, handles, or fastenings attach. Ask whether someone would actually use an object that way. A coat needs a surface that can take its weight and looks like somewhere a person would leave it. Show what makes a fantastic or unfamiliar mechanism work within the picture. |
| `finish` | Check that the clearest edges and strongest values guide the eye to the intended subject. Group background detail, follow shadows to their sources, and check awkward overlaps, doubled objects, stray lettering, and title margins. |
| `visibleTitle` | Uncover the title and transcribe the actual lettering. Check for one readable title, comfortably inside the cover. The story step compares this transcription with the index. |

Give a location and a reason for each blocking issue. An isolated grip, stray object, or lettering problem can be corrected in place. Restage the camera or the action when the doorway, street, or room can't be traced. Read the new candidate at both sizes.

## 2. Story accuracy

Check that the visible moment promises the right story. Use the current prose and any specific directions or approved visual references from the author. Check who is doing what, the relationship or change that matters, what has to be true for it to happen, and how much the cover reveals. Cite a line or short passage and name the evidence you can see in the image.

Use creative latitude in the staging. A door can open onto a courtyard to bring the crowd into a confrontation. Two coats can go on a rail or stay outside the frame if their placement is incidental. A representative object can carry a cover when its recognizable features or visible change suggest the story. Preserve the cause, the character's agency, and any details the original request makes important. Record a meaningful liberty with its purpose in `creativeChoices`.

## Recovered cover direction

These precedents are in the Git history of the writing repository, `story-computing-machine`. They are useful as visual and editorial references for the cover. Read a file there with `git show REVISION:PATH`.

- `64935a6c` contains `universe/art.md` and `.codex/agents/story-title-illustrator.toml`. The painted collection used broad value shapes, selective detail, connected shadows, and light and color chosen for the story. The current comic treatment carries those composition principles forward. The old illustrator also checked the saved image at full and card size and kept only the finished cover in the story package.
- `705373cc` contains `studies/cover-style-2026-09-28/style-brief.md` and the study report. The user accepted `candidates/all-accounts-due/painted-v3.jpg` as the detail benchmark. Six chambers and a pointer stay distinct against broad dark and gold shapes. Give mechanical details that affect the visual idea that level of clarity.
- `488a44b3` records the preferred cover restorations and the fixes to anatomy, action, and reference accuracy. In *A Lock on the Inside*, one apprentice visibly operates the inside bolt. The arm, hand, latch, and door belong to the same action.
- `b7eb6352` and `e072d506` record the fixes to *All the Roads to Madder* in `stories/dakotas-bounty/notes.md`. The platform edge, stairs at its short end, and truck lane had to read in the actual cover. The later crop gave Dakota more space while keeping those connections visible.
- `7d090ab5` keeps the rider's pose, camera angle, forecourt, and hard sunlight in *Dead Man's Entry*. Specify what each reference contributes. Check the edition as well as the filename. The older *The Tune She Kept* at `4ab2009b` has a different cast and scene from the current story with Nell and Robin.

Save and show only the approved cover. Keep working copies and review records in the Git-ignored `.cache/cover-tests/` run folder.
