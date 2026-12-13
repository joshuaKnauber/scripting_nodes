"""scripts/changelog.py, the parser of CHANGELOG.md (release notes).

Plain Python: CI's lint job runs it without Blender
(`python3 -m unittest discover -s tests -p test_changelog.py`); the Blender
suite picks it up too."""

import datetime
import importlib.util
import os
import unittest

_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "changelog.py",
)
_spec = importlib.util.spec_from_file_location("sn_changelog", _PATH)
changelog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(changelog)

SAMPLE = """# Changelog

<!-- intro, ignored -->

## 1.1.0-beta.1 - 2026-02-01

### Added

- A node

```md
## not a heading in a code block
```

## 1.0.0 - 2026-01-01

First release.
"""


class TestChangelog(unittest.TestCase):
    def test_entries(self):
        entries = changelog.parse(SAMPLE)
        self.assertEqual([e.version for e in entries], ["1.1.0-beta.1", "1.0.0"])
        self.assertEqual(entries[0].date, datetime.date(2026, 2, 1))
        self.assertEqual(changelog.latest(entries).version, "1.1.0-beta.1")

    def test_notes(self):
        entries = changelog.parse(SAMPLE)
        body = changelog.notes(entries, "1.1.0-beta.1")
        self.assertTrue(body.startswith("### Added"))
        self.assertIn("## not a heading in a code block", body)
        self.assertTrue(body.endswith("```"))
        self.assertEqual(changelog.notes(entries, "v1.0.0"), "First release.")
        with self.assertRaises(changelog.ChangelogError):
            changelog.notes(entries, "2.0.0")

    def test_malformed_headings(self):
        for heading in (
            "## 1.0.0",
            "## v1.0.0 - 2026-01-01",
            "## 1.0.0 – 2026-01-01",
            "## 1.0 - 2026-01-01",
            "## 1.0.0 - 2026-13-01",
            "## Unreleased",
        ):
            with self.subTest(heading=heading):
                with self.assertRaises(changelog.ChangelogError):
                    changelog.parse(f"# Changelog\n\n{heading}\n\n- x\n")

    def test_duplicate(self):
        text = "## 1.0.0 - 2026-01-02\n\n- b\n\n## 1.0.0 - 2026-01-01\n\n- a\n"
        with self.assertRaisesRegex(changelog.ChangelogError, "already on line 1"):
            changelog.parse(text)

    def test_check(self):
        entries = changelog.parse(SAMPLE)
        self.assertEqual(changelog.check(entries, "1.1.0-beta.1"), [])
        self.assertEqual(len(changelog.check(entries, "1.1.0-beta.2")), 1)
        self.assertTrue(changelog.check([], "1.0.0"))
        # newest first
        swapped = changelog.parse(
            "## 1.0.0 - 2026-01-01\n\n- a\n\n## 1.1.0 - 2026-02-01\n\n- b\n"
        )
        self.assertTrue(changelog.check(swapped, "1.0.0"))
        empty = changelog.parse("## 1.0.0 - 2026-01-01\n\n")
        self.assertTrue(changelog.check(empty, "1.0.0"))

    def test_repo_changelog(self):
        """CHANGELOG.md parses and has an entry with notes for the manifest's
        version (whether it's on top is CI's `changelog.py check`)."""
        with open(changelog.CHANGELOG, encoding="utf-8") as f:
            entries = changelog.parse(f.read())
        version = changelog.manifest_version()
        self.assertTrue(changelog.notes(entries, version).strip())


if __name__ == "__main__":
    unittest.main()
