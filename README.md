# Story Computing Machine website

This repository publishes the Living Library, story readers, and their covers. The writing collection lives in the [source repository](https://github.com/BoundlessStudio/story-computing-machine). [Visit the library](https://stories.rgbknights.com/).

The website’s publication catalogs were reset on November 30, 2026. The header counts published stories and covers, and the library shows its publication status with or without JavaScript. Former gallery URLs redirect to the library. Both room themes and the accessible fallback work with an empty catalog.

The build reads the local publication snapshots in `content/catalog.json` and `content/art.json`. It prepares the new site in a temporary directory before replacing the previous output. It protects the site sources and only includes published stories in the readers, feeds and sitemap. The guide checks the published catalog before requesting questions or recommendations from OpenRouter.

The library lists stories newest first. Stories from the r/WritingPrompts dataset use the original prompt’s UTC posting date. Each `promptSource` stores the selection’s dataset ID, the Reddit post ID, and the submission’s `postedAt` timestamp. The reader links to the original post. [WritingPrompts selections](https://github.com/BoundlessStudio/story-computing-machine/blob/9cd6c3e2fe22d5a59184bd58b4550b11a01e87e1/stories/suggestions.tsv) · [Archived submissions](https://huggingface.co/datasets/sileod/reddit-WritingPrompts/tree/80d58369614c23d08154c0ede086f3ef068e1158/submissions)

Prompts from the story repository use the original capture date when the prompt names one. Otherwise, the library uses the earliest preserved prompt commit or an earlier timestamp on the draft written from that prompt. The catalog records the date as `promptSource.recordedAt` in Toronto time and keeps the source commit, file path, and type of evidence. Date-only ties appear alphabetically. A story without a prompt record uses its manuscript date in `created` and `createdAt`.

## Story covers

Read the story and choose a visual idea that invites the reader in. Generate one portrait with the exact title. Review the image on its own first for composition, coherent space, believable actions, and legible lettering. Then check the same image against the story, allowing deliberate changes to the staging. [Cover instructions](.agents/skills/story-covers/SKILL.md)

Use only the original images supplied with the story's prompt as visual references. `python scripts/story_cover.py SOURCE --list-references` finds them in the story's current `art/references/` directory. Prepare an edit of the draft with `--reference-edit` and name what to carry over from each selected original with `--reference`. Check those details against the final cover and the manuscript before publishing. [Reference instructions](.agents/skills/story-covers/SKILL.md#attach-original-prompt-art)

Finish a passing cover with `python scripts/story_cover.py SOURCE --publish COVER.png --review REVIEW.json`. The command uploads to the existing RGBKnights `story-computing-machine` R2 bucket and verifies the PNG at its public `https://art.rgbknights.com/story-covers/<slug>.<sha256>.png` URL. It prints the URL and records it in `content/catalog.json` when the matching story revision is already listed. If the story is awaiting publication, use the printed URL in its `cover` field when adding it.

For local cover runs, authorize the dedicated `rgbknights-story-covers` Wrangler profile and select only RGBKnights. Wrangler stores the login with the OS keyring.

```powershell
$env:CLOUDFLARE_AUTH_USE_KEYRING = "true"
npx wrangler auth create rgbknights-story-covers --scopes account:read user:read workers:write
```

A runner can also use `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_R2_API_TOKEN` with Workers R2 Storage Write access for RGBKnights. That token takes precedence. The command can verify and record an existing public R2 cover without a login when the PNG matches the approved bytes. Use `--save` for local review files.

## Run locally

Install Python and Node.js 24, then:

```powershell
python -m pip install -r requirements.txt
npm ci
python -m unittest discover -s tests -p 'test_*.py'
npm run check
npm run test:ts
npm run build:site
```

Run `npm run dev` to view the site at <http://127.0.0.1:8787/>. An ignored `.dev.vars` file with `OPENROUTER_API_KEY=...` is needed only for guide API requests. Both builds use the same local catalogs. The offline build uses local images for the flying books.

## Deploy to Cloudflare Workers

The Worker serves the API and static `_site` assets together. It requires a Cloudflare account with the `stories.rgbknights.com` zone and a Worker secret named `OPENROUTER_API_KEY`. Never place that key in a public repository, a GitHub variable, or a client file. `wrangler.jsonc` configures a per-IP rate limit of 15 guide API calls per minute.

The `.github/workflows/worker.yml` workflow deploys a `workers.dev` preview when manually dispatched with the default `preview` target. Set the GitHub Actions secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, and `OPENROUTER_API_KEY` first; the workflow uploads the last value as a Worker secret. The production deployment runs on pushes to `main` when the repository variable `CLOUDFLARE_ENABLED=true`, or through a manual `production` dispatch. The `stories.rgbknights.com` custom domain is configured in `wrangler.jsonc` and served by the Worker. GitHub Pages has been removed from this repository; `.github/workflows/site-check.yml` only builds and tests the site.

Cloudflare assets serve the reader paths and site pages. Library cards and readers use the cover URLs from the catalog, and the desk loads those PNGs through the site's origin. The site build packs the published covers into a shared texture for the flying books. It reuses local copies that match the published images and fetches any missing covers from R2 during an online build. If OpenRouter is unavailable, the guide presents a link to `/library/`. The built `guide-catalog.json` serves the public catalog and full story text.

The Living Library shelves every book before the room opens. Up to 100 books fly into the swarm, and the room trades one swarm book for a shelved book about every three seconds while animations are running. The shelves fit 2,352 full-size books and use smaller bindings for larger collections.
