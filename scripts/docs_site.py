"""The documentation site: the documents staged for Great Docs, and its result finished (docs/specs/docs-site.md).

    python3 scripts/docs_site.py stage OUT [--ref REF]   # what `great-docs build` reads, in OUT
    python3 scripts/docs_site.py finish SITE             # exits 1 when a link inside the built site leads nowhere

The documents stay written for GitHub. The staged copies differ in what the site needs: a title in the front matter,
Quarto's extension and its form of a Mermaid diagram, a few names, and links to files that are not on the site, which go
to GitHub at REF (a release's tag; main by default).
"""

import argparse
import json
import posixpath
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/jan-ru/control-tower/blob/"

#: The folders that are published whole, as sections of the site (great-docs.yml).
FOLDERS = ("policies", "procedures", "adr", "specs", "research")
#: The files with another place on the site than their own. Great Docs makes the home page from README.md, and a
#: folder's README is its index page; it generates the other folders' index pages, so the spec of the index moves over.
PLACES = {
    "README.md": "README.md",
    "docs/vision.md": "overview/vision.qmd",
    "docs/governance.md": "overview/governance.qmd",
    "docs/services.md": "overview/services.qmd",
    "docs/adr/README.md": "adr/index.qmd",
    "docs/research/README.md": "research/index.qmd",
    "docs/specs/index.md": "specs/index-file.qmd",
}

LINK = re.compile(r"(?<=\]\()[^)\s]+(?=\))")
CODE = re.compile(r"^(?P<fence>```+).*?^(?P=fence)[ \t]*$|(?P<ticks>`+)(?!`).+?(?<!`)(?P=ticks)(?!`)", re.M | re.S)
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
H1 = re.compile(r"^# (.+)\n", re.M)
BADGE = re.compile(r"^\[!\[.*\n", re.M)
#: Great Docs' box on the home page with two files that it only makes for an API reference.
AGENTS_BOX = re.compile(r'<section id="ai--agents".*?</section>', re.S)


def published(root: Path) -> dict[str, str]:
    """Where each published document is on the site, by its path in the repository."""
    places = dict(PLACES)
    for folder in FOLDERS:
        for path in sorted((root / "docs" / folder).glob("*.md")):
            name = f"{folder}-{path.stem}" if path.name[0].isdigit() else path.stem  # Great Docs drops a leading number
            places.setdefault(f"docs/{folder}/{path.name}", f"{folder}/{name}.qmd")
    return places


def link(target: str, source: str, places: dict[str, str], ref: str) -> str:
    """A link's target as the staged copy of `source` needs it: another page of the site, or GitHub."""
    parts = urlsplit(target)
    if parts.scheme or not parts.path:
        return target
    pages = {**places, "README.md": "index.qmd", **{f"docs/{folder}": f"{folder}/index.qmd" for folder in FOLDERS}}
    page = pages.get(posixpath.normpath(posixpath.join(posixpath.dirname(source), parts.path)))
    if page is None:
        return urljoin(f"{GITHUB}{ref}/{source}", target)
    fragment = f"#{parts.fragment}" if parts.fragment else ""
    return posixpath.relpath(page, posixpath.dirname(places[source]) or ".") + fragment


def staged(text: str, source: str, places: dict[str, str], ref: str) -> str:
    """The document as the site needs it."""
    code = [match.span() for match in CODE.finditer(text)]

    def relink(match: re.Match[str]) -> str:
        if any(start < match.start() < end for start, end in code):
            return match[0]
        return link(match[0], source, places, ref)

    text = LINK.sub(relink, text)
    text = re.sub(r"^```mermaid$", "```{mermaid}", text, flags=re.M)
    if source == "README.md":  # Great Docs reads the home page's title from its heading
        return BADGE.sub("", text)  # they are for GitHub, and would come from another site
    front = FRONT_MATTER.match(text)
    fields, body = (front[1].splitlines(), text[front.end():]) if front else ([], text)
    heading = H1.search(body)
    if heading is None:
        raise ValueError(f"{source} has no title: a line that starts with `# `")
    fields.insert(0, "title: " + json.dumps(heading[1].replace("`", ""), ensure_ascii=False))
    body = body[:heading.start()] + body[heading.end():]
    return "---\n" + "\n".join(fields) + "\n---\n" + body


def stage(root: Path, out: Path, ref: str) -> None:
    """Writes what `great-docs build` reads into `out`, a folder that does not exist yet."""
    places = published(root)
    out.mkdir(parents=True)
    shutil.copy(root / "great-docs.yml", out)
    for source, place in places.items():
        (out / place).parent.mkdir(exist_ok=True)
        (out / place).write_text(staged((root / source).read_text(encoding="utf-8"), source, places, ref),
                                 encoding="utf-8")


class Page(HTMLParser):
    """The ids on a page and the links it has."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name == "id" and value:
                self.ids.add(value)
            elif name == "href" and tag == "a" and value:
                self.links.append(value)


def broken(site: Path) -> list[str]:
    """Each link from a page of the built site to a page, or a place on a page, that the site does not have."""
    pages = {path.relative_to(site).as_posix(): Page(path.read_text(encoding="utf-8")) for path in site.rglob("*.html")}
    found = []
    for name, page in sorted(pages.items()):
        for href in dict.fromkeys(page.links):
            parts = urlsplit(href)
            if parts.scheme or parts.netloc or href == "#":
                continue
            path = unquote(parts.path)
            target = posixpath.normpath(posixpath.join("." if path.startswith("/") else posixpath.dirname(name),
                                                       path.lstrip("/"))) if path else name
            if (site / target).is_dir():
                target = posixpath.normpath(f"{target}/index.html")
            if not (site / target).is_file():
                found.append(f"{name}: {href}")
            elif parts.fragment and target in pages and unquote(parts.fragment) not in pages[target].ids:
                found.append(f"{name}: {href}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The documentation site: stage its documents, finish its result.")
    commands = parser.add_subparsers(dest="command", required=True)
    staging = commands.add_parser("stage")
    staging.add_argument("out", type=Path)
    staging.add_argument("--ref", default="main")
    commands.add_parser("finish").add_argument("site", type=Path)
    args = parser.parse_args(argv)
    if args.command == "stage":
        stage(ROOT, args.out, args.ref)
        return 0
    home = args.site / "index.html"
    if not home.is_file():
        print(f"{args.site} has no index.html", file=sys.stderr)
        return 1
    home.write_text(AGENTS_BOX.sub("", home.read_text(encoding="utf-8")), encoding="utf-8")
    found = broken(args.site)
    for line in found:
        print(f"leads nowhere: {line}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
