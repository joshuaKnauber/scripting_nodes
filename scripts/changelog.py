"""Read CHANGELOG.md, the source of the release notes.

    python scripts/changelog.py latest            # version of the top entry
    python scripts/changelog.py notes <version>   # body of that entry
    python scripts/changelog.py check             # headings are valid, top = manifest

Entries are newest first, one `## <version> - <YYYY-MM-DD>` heading each
(version as in blender_manifest.toml, no "v"). Everything up to the next
entry heading is its body; text before the first entry is ignored.
Stdlib only: CI runs it without dependencies.
"""

import argparse
import datetime
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = REPO_ROOT / "CHANGELOG.md"
MANIFEST = REPO_ROOT / "addon" / "scripting_nodes" / "blender_manifest.toml"

VERSION = r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?"
HEADING = re.compile(
    rf"^## (?P<version>{VERSION}) - (?P<date>\d{{4}}-\d{{2}}-\d{{2}})$"
)


class ChangelogError(Exception):
    pass


@dataclass
class Entry:
    version: str
    date: datetime.date
    body: str
    line: int


def parse(text: str) -> list[Entry]:
    """Entries in file order (newest first). Raises ChangelogError on a
    malformed `## ` heading, a bad date or a version that appears twice."""
    entries = []
    body: list[str] = []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            fence = None if fence == marker else fence or marker
        if fence or not line.startswith("## "):
            body.append(line)
            continue
        match = HEADING.match(line.rstrip())
        if not match:
            raise ChangelogError(
                f"line {number}: expected '## <version> - <YYYY-MM-DD>', got {line!r}"
            )
        try:
            date = datetime.date.fromisoformat(match["date"])
        except ValueError:
            raise ChangelogError(
                f"line {number}: invalid date {match['date']!r}"
            ) from None
        if entries:
            entries[-1].body = _join(body)
        body = []
        entries.append(Entry(match["version"], date, "", number))
    if entries:
        entries[-1].body = _join(body)

    seen = {}
    for entry in entries:
        if entry.version in seen:
            raise ChangelogError(
                f"line {entry.line}: {entry.version} is already on line "
                f"{seen[entry.version]}"
            )
        seen[entry.version] = entry.line
    return entries


def _join(lines: list[str]) -> str:
    return "\n".join(lines).strip("\n")


def latest(entries: list[Entry]) -> Entry:
    if not entries:
        raise ChangelogError("no entries ('## <version> - <YYYY-MM-DD>')")
    return entries[0]


def notes(entries: list[Entry], version: str) -> str:
    version = version.removeprefix("v")
    for entry in entries:
        if entry.version == version:
            return entry.body
    raise ChangelogError(f"no entry for {version}")


def check(entries: list[Entry], manifest_version: str) -> list[str]:
    """Problems that should stop a release (empty: fine)."""
    if not entries:
        return ["no entries ('## <version> - <YYYY-MM-DD>')"]
    problems = []
    top = entries[0]
    if top.version != manifest_version:
        problems.append(
            f"top entry is {top.version}, blender_manifest.toml has "
            f"{manifest_version}: add an entry for {manifest_version} "
            "(or set the manifest to the top entry)"
        )
    if not top.body.strip():
        problems.append(f"the entry for {top.version} has no notes")
    for newer, older in zip(entries, entries[1:]):
        if newer.date < older.date:
            problems.append(
                f"line {newer.line}: {newer.version} ({newer.date}) is older than "
                f"{older.version} below it ({older.date}): newest first"
            )
    return problems


def manifest_version(path: Path = MANIFEST) -> str:
    return tomllib.loads(path.read_text(encoding="utf-8"))["version"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--file", type=Path, default=CHANGELOG)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("latest", help="print the version of the top entry")
    notes_parser = commands.add_parser("notes", help="print an entry's body")
    notes_parser.add_argument("version")
    commands.add_parser("check", help="validate, compare with the manifest")
    args = parser.parse_args(argv)

    try:
        entries = parse(args.file.read_text(encoding="utf-8"))
        if args.command == "latest":
            print(latest(entries).version)
        elif args.command == "notes":
            print(notes(entries, args.version))
        else:
            problems = check(entries, manifest_version())
            for problem in problems:
                print(f"{args.file.name}: {problem}", file=sys.stderr)
            if problems:
                return 1
            print(f"{args.file.name}: OK ({entries[0].version})")
    except (ChangelogError, OSError) as exc:
        print(f"{args.file.name}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
