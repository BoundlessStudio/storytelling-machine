"""Make one cover prompt from the story and save its finished portrait PNG."""

import argparse
from html import unescape
from io import BytesIO
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from PIL import Image


COVERS = Path(__file__).resolve().parents[1] / "static" / "story-covers"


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


def cover_prompt(title: str, story: str) -> str:
    return (
        "Illustrate one portrait front cover for the story below, in a 9:16 frame. "
        "Choose a specific moment that makes a new reader curious. Let the action, setting "
        "and mood come from the story. Use clean comic-book linework and a composition "
        "that reads at thumbnail size. Draw the exact title once as the only cover lettering.\n\n"
        f"Title: {title}\n\nStory:\n{story}"
    )


def save_cover(slug: str, image: Path) -> Path:
    data = image.read_bytes()
    with Image.open(BytesIO(data), formats=["PNG"]) as cover:
        if cover.is_animated or cover.width >= cover.height:
            raise ValueError("Supply one static portrait PNG.")
        cover.verify()
    with Image.open(BytesIO(data)) as cover:
        cover.load()
    COVERS.mkdir(parents=True, exist_ok=True)
    destination = COVERS / f"{slug}.png"
    draft = NamedTemporaryFile(dir=COVERS, delete=False)
    temporary = Path(draft.name)
    try:
        with draft:
            draft.write(data)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="The complete story Markdown file.")
    parser.add_argument("--title", help="Exact title for a standalone story without a heading or index entry.")
    parser.add_argument("--save", type=Path, metavar="COVER.png", help="Save the image generator's finished cover.")
    args = parser.parse_args()
    slug, title, story = read_story(args.source, args.title)
    print(save_cover(slug, args.save) if args.save is not None else cover_prompt(title, story))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, SyntaxError, ValueError) as error:
        sys.exit(str(error))
