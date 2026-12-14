"""Validate tracked and proposed JSON and Markdown files."""

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]]+\]\(([^)]+)\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^#{1,6} +(.+?)\s*#*\s*$")


def proposed_files():
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
    )
    return {ROOT / name.decode("utf-8") for name in names.split(b"\0") if name}


def parsed_markdown(path):
    text = path.read_text(encoding="utf-8")
    problems = []
    links = []
    anchors = set()
    fence = ""
    first_heading = False
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if match:
            marker, suffix = match.groups()
            if not fence:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not suffix.strip():
                fence = ""
            continue
        if fence:
            continue
        heading = HEADING.match(line)
        if heading:
            first_heading |= line.startswith("# ")
            slug = re.sub(r"[^\w -]", "", heading[1].lower()).replace(" ", "-")
            candidate = slug
            suffix = 1
            while candidate in anchors:
                candidate = f"{slug}-{suffix}"
                suffix += 1
            anchors.add(candidate)
        for link in LINK.findall(line):
            links.append((number, link))
    if fence:
        problems.append("Unclosed fenced code block")
    if not first_heading and path.parent.name != "ISSUE_TEMPLATE":
        problems.append("Missing top-level heading")
    if not text.endswith("\n"):
        problems.append("Missing final newline")
    return links, anchors, problems


def main():
    paths = proposed_files()
    failures = []
    documents = {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        if path.is_symlink() or not path.is_file():
            failures.append(f"{relative}: expected regular publication file")
            continue
        if path.suffix == ".json":
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, OSError) as error:
                failures.append(f"{relative}: {error}")
        elif path.suffix == ".md":
            links, anchors, problems = parsed_markdown(path)
            documents[path] = links, anchors
            failures.extend(f"{relative}: {problem}" for problem in problems)
    for path, (links, _) in documents.items():
        for number, link in links:
            url = urlsplit(link.strip("<>"))
            if url.scheme in {"https", "http", "mailto"}:
                continue
            target = path if not url.path else (path.parent / unquote(url.path)).resolve()
            if (url.scheme or url.netloc or target not in paths
                    or url.fragment and unquote(url.fragment) not in documents.get(target, ([], set()))[1]):
                failures.append(f"{path.relative_to(ROOT)}:{number}: invalid internal link {link}")
    english = {path.name for path in documents if path.parent == ROOT / "docs/en"}
    ukrainian = {path.name for path in documents if path.parent == ROOT / "docs/uk"}
    if not english or english != ukrainian:
        failures.append("English and Ukrainian document sets differ")
    for name in english & ukrainian:
        for lang, other in (("en", "uk"), ("uk", "en")):
            links, _ = documents[ROOT / "docs" / lang / name]
            if f"../{other}/{name}" not in {link for _, link in links}:
                failures.append(f"docs/{lang}/{name}: missing translation link")
    if failures:
        print("\n".join(failures))
        return 1
    print(f"Validated {len(documents)} Markdown files and {len(english)} translation pairs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
