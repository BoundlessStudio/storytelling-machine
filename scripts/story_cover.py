"""Prepare, review, and publish one story cover."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
from html import unescape
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import unicodedata

from PIL import Image

if __package__:
    from .publish_covers import upload_cover
else:
    from publish_covers import upload_cover

ROOT = Path(__file__).resolve().parents[1]
COVERS = ROOT / "static" / "story-covers"
CATALOG = ROOT / "content" / "catalog.json"
VISUAL_FIELDS = ("thumbnail", "space", "physical", "finish", "visibleTitle")
STORY_FIELDS = ("excerpt", "fidelity")


def read_story(source: Path, supplied_title: str | None = None) -> tuple[str, str, str]:
    source = source.resolve()
    slug = source.parent.name if source.name == "story.md" else source.stem
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Use a story slug for the folder containing story.md or for the Markdown filename.")
    story = source.read_text(encoding="utf-8-sig").strip()
    if not story:
        raise ValueError("The story is empty.")
    title = ""
    index = source.parent.parent / "INDEX.md"
    if source.name == "story.md" and index.is_file():
        link = r"^\|\s*\[((?:\\.|[^\]\\\n])*)\]\((?:\./)?" + re.escape(slug) + r"/story\.md\)\s*\|"
        titles = set(re.findall(link, index.read_text(encoding="utf-8-sig"), re.MULTILINE))
        if len(titles) > 1:
            raise ValueError(f"Conflicting titles for {slug} in the writing index.")
        if titles:
            title = unescape(re.sub(r"\\([^\w\s])", r"\1", titles.pop()))
    if not title:
        heading = re.fullmatch(r"#\s+(.+?)\s*", story.splitlines()[0])
        title = re.sub(r"\s+#+$", "", heading[1]) if heading else ""
    if title and supplied_title is not None and supplied_title != title:
        raise ValueError(f"The story's title is {title!r}.")
    title = title or (supplied_title or "").strip()
    if not title or len(title.splitlines()) != 1:
        raise ValueError("Supply the exact story title with --title.")
    return slug, title, story


def cover_prompt(title: str, story: str, *, direction: str | None = None, excerpt: str | None = None) -> str:
    instructions = (
        "Illustrate one full-bleed front cover in a 9:16 portrait frame. Make a specific "
        "moment from the story readable at thumbnail size with the title covered. Give "
        "the image a clear focal point and show an action, reaction, or change that makes "
        "a reader curious about what happens next. Include a detail distinctive to this story. "
        "Use broad value shapes with the sharpest detail on the focal subject. Default to "
        "clean comic-book contours and flat color shapes. Follow any medium specified in "
        "the cover direction. Use connected shadows that clarify the forms. "
        "Stage the scene for the cover. Simplify the surroundings and move incidental details "
        "when it makes the action clearer. Draw a coherent viewpoint, usable routes, and "
        "believable scale, contact and support. Make any story-specific impossibility legible. "
        "Let the palette and viewpoint fit the scene. Give the title clear space and strong "
        "contrast. Draw the exact title once as the only cover lettering. Preserve its spelling, "
        "capitalization, accents, and punctuation."
    )
    heading = f"{instructions}\n\nTitle: {title}"
    if direction is None and excerpt is None:
        return f"{heading}\n\nStory:\n{story}"
    if not (direction and direction.strip() and excerpt and excerpt.strip()):
        raise ValueError("Supply a nonempty --direction and --excerpt together.")
    if " ".join(excerpt.split()) not in " ".join(story.split()):
        raise ValueError("Copy the excerpt directly from the story.")
    return (
        f"{heading}\n\nCover direction:\n{direction.strip()}"
        f"\n\nStory excerpt for visual context:\n{excerpt.strip()}"
    )


def cover_size(data: bytes) -> tuple[int, int]:
    with Image.open(BytesIO(data), formats=["PNG"]) as cover:
        if cover.is_animated or cover.width >= cover.height:
            raise ValueError("Supply one static portrait PNG.")
        cover.verify()
    with Image.open(BytesIO(data)) as cover:
        cover.load()
        return cover.size


def review_packet(data: bytes) -> dict:
    return {"imageSha256": sha256(data).hexdigest(), "size": list(cover_size(data)),
            "visual": {"verdict": "pending", **dict.fromkeys(VISUAL_FIELDS, "")}}


def passing_review(review: dict, stage: str, fields: tuple[str, ...]) -> dict:
    section = review.get(stage)
    if not isinstance(section, dict) or section.get("verdict") != "pass":
        raise ValueError(f"The cover needs a passing {stage} review.")
    missing = [field for field in fields if not isinstance(section.get(field), str) or not section[field].strip()]
    if missing:
        raise ValueError(f"The {stage} reviewer needs to record {', '.join(missing)}.")
    return section


def visual_review(data: bytes, review: object) -> dict:
    if not isinstance(review, dict) or review.get("imageSha256") != sha256(data).hexdigest():
        raise ValueError("The visual review must match this cover image. Review the current candidate.")
    return passing_review(review, "visual", VISUAL_FIELDS)


def check_review_title(visible_title: str, title: str) -> None:
    def printed(text: str) -> str:
        return unicodedata.normalize("NFC", " ".join(text.split()))

    if printed(visible_title) != printed(title):
        raise ValueError(f"The title on the cover must read {title!r}. Review the corrected image.")


def story_revision(slug: str, title: str, story: str) -> dict:
    return {"slug": slug, "title": title, "sourceSha256": sha256(story.encode("utf-8")).hexdigest()}


def check_story_review(review: dict, edition: dict, story: str) -> None:
    section = passing_review(review, "story", STORY_FIELDS)
    if any(section.get(key) != value for key, value in edition.items()):
        raise ValueError("The story review must match the current story and title.")
    if " ".join(section["excerpt"].split()) not in " ".join(story.split()):
        raise ValueError("Copy the review excerpt directly from the story.")


def replace_file(destination: Path, data: bytes) -> None:
    draft = NamedTemporaryFile(dir=destination.parent, delete=False)
    temporary = Path(draft.name)
    try:
        with draft:
            draft.write(data)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def save_cover(slug: str, image: Path | bytes) -> Path:
    data = image if isinstance(image, bytes) else image.read_bytes()
    cover_size(data)
    COVERS.mkdir(parents=True, exist_ok=True)
    destination = COVERS / f"{slug}.png"
    replace_file(destination, data)
    return destination


def catalog_entry(catalog: dict, slug: str, title: str, story: str) -> dict | None:
    matches = [item for item in catalog["stories"] if item["slug"] == slug]
    if len(matches) > 1:
        raise ValueError(f"The site catalog has multiple entries for {slug}.")
    if not matches:
        return None
    entry = matches[0]
    if entry["title"] != title or entry["body"].strip() != story:
        raise ValueError(f"The site catalog entry for {slug} must match the reviewed story revision.")
    return entry


@contextmanager
def catalog_write_lock():
    cache = CATALOG.parent.parent / ".cache"
    cache.mkdir(exist_ok=True)
    with (cache / "cover-catalog.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield


def publish_cover(slug: str, title: str, story: str, data: bytes) -> str:
    cover_size(data)
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    catalog_entry(catalog, slug, title, story)
    url = upload_cover(slug, data)
    with catalog_write_lock():
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        entry = catalog_entry(catalog, slug, title, story)
        if entry is not None and entry.get("cover") != url:
            entry["cover"] = url
            replace_file(CATALOG, (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="The complete story Markdown file.")
    parser.add_argument("--title", help="Exact title for a standalone story without a heading or index entry.")
    parser.add_argument("--direction", help="Describe the moment and how the cover shows it.")
    parser.add_argument("--excerpt", help="A verbatim passage for the cover direction.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--review-image", type=Path, metavar="COVER.png", help="Start visual review of a candidate.")
    modes.add_argument("--review-story", type=Path, metavar="COVER.png", help="Open story review after visual approval.")
    modes.add_argument("--save", type=Path, metavar="COVER.png", help="Save a cover with both reviews passed.")
    modes.add_argument("--publish", type=Path, metavar="COVER.png",
                       help="Upload a cover with both reviews passed and record its verified R2 URL.")
    parser.add_argument("--review", type=Path, metavar="REVIEW.json", help="The cover's review record.")
    args = parser.parse_args()
    image = args.review_image or args.review_story or args.save or args.publish
    if image and (args.direction is not None or args.excerpt is not None):
        parser.error("--direction and --excerpt are for preparing a cover prompt.")
    if bool(args.review) != bool(args.review_story or args.save or args.publish):
        parser.error("Use --review with --review-story, --save, or --publish.")
    if image is None:
        _, title, story = read_story(args.source, args.title)
        print(cover_prompt(title, story, direction=args.direction, excerpt=args.excerpt))
        return

    data = image.read_bytes()
    if args.review_image is not None:
        print(json.dumps(review_packet(data), ensure_ascii=False, indent=2))
        return

    review = json.loads(args.review.read_text(encoding="utf-8-sig"))
    visual = visual_review(data, review)
    slug, title, story = read_story(args.source, args.title)
    check_review_title(visual["visibleTitle"], title)
    edition = story_revision(slug, title, story)
    if args.review_story is not None:
        review["story"] = {**edition, "verdict": "pending", **dict.fromkeys(STORY_FIELDS, ""), "creativeChoices": ""}
        print(json.dumps(review, ensure_ascii=False, indent=2))
    else:
        check_story_review(review, edition, story)
        if args.publish is not None:
            print(publish_cover(slug, title, story, data))
        else:
            print(save_cover(slug, data))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, SyntaxError, ValueError) as error:
        sys.exit(str(error))
