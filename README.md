# Story Computing Machine website

This repository publishes the Living Library, story readers, and their covers. The writing collection lives in the [source repository](https://github.com/BoundlessStudio/story-computing-machine). [Visit the library](https://stories.rgbknights.com/).

The website’s publication catalogs were reset on November 30, 2026. The header counts published stories and covers, and the library shows its publication status with or without JavaScript. Former gallery URLs redirect to the library. Both room themes and the accessible fallback work with an empty catalog.

The build reads the local publication snapshots in `content/catalog.json` and `content/art.json`. It prepares the new site in a temporary directory before replacing the previous output. It protects the site sources and only includes published stories in the readers, feeds and sitemap. The guide checks the published catalog before requesting questions or recommendations from OpenRouter.

## Story covers

Read the story and choose a visual idea that invites the reader in. Generate one portrait with the exact title. Review the image on its own first for composition, coherent space, believable actions, and legible lettering. Then check the same image against the story, allowing deliberate changes to the staging. Save the approved cover to `static/story-covers/<slug>.png`. Include the reviewed story in `content/catalog.json` to publish it with its cover. [Cover instructions](.agents/skills/story-covers/SKILL.md)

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

Run `npm run dev` to view the site at <http://127.0.0.1:8787/>. An ignored `.dev.vars` file with `OPENROUTER_API_KEY=...` is needed only for guide API requests. Both normal and offline builds use the same local catalogs.

## Deploy to Cloudflare Workers

The Worker serves the API and static `_site` assets together. It requires a Cloudflare account with the `stories.rgbknights.com` zone and a Worker secret named `OPENROUTER_API_KEY`. Never place that key in a public repository, a GitHub variable, or a client file. `wrangler.jsonc` configures a per-IP rate limit of 15 guide API calls per minute.

The `.github/workflows/worker.yml` workflow deploys a `workers.dev` preview when manually dispatched with the default `preview` target. Set the GitHub Actions secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, and `OPENROUTER_API_KEY` first; the workflow uploads the last value as a Worker secret. The production deployment runs on pushes to `main` when the repository variable `CLOUDFLARE_ENABLED=true`, or through a manual `production` dispatch. The `stories.rgbknights.com` custom domain is configured in `wrangler.jsonc` and served by the Worker. GitHub Pages has been removed from this repository; `.github/workflows/site-check.yml` only builds and tests the site.

Before deployment, the workflow confirms the configured Cloudflare account owns the Worker for `stories.rgbknights.com`. It uploads approved covers from the built edition to the private `storytelling-machine-covers` R2 bucket, creates the bucket if needed, and uses image hashes to reuse unchanged uploads. Give the Cloudflare API token Workers R2 Storage Write access for the site's account, or set the Actions secret `CLOUDFLARE_R2_API_TOKEN` to a separate token with that permission.

Cloudflare assets serve the published reader paths and site pages. The Worker handles `/`, `/api/*`, and the published cover URLs, which resolve to the approved image revisions in R2. Local builds include the approved PNGs for offline preview. If OpenRouter is unavailable, the guide presents a link to `/library/`. The built `guide-catalog.json` serves the public catalog and full story text.
