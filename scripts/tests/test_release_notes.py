"""Tests of release_notes.py."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import release_notes  # noqa: E402

LOG = "# Changelog\n\n## 2.4.1\n\n- New.\n\n## 2.4.0\n\n- Old.\n\n## 2.3.0\n"


class ReleaseNotesTest(unittest.TestCase):
    def test_only_the_part_of_the_version(self):
        text = release_notes.notes(LOG, "2.4.1")
        self.assertTrue(text.startswith("- New.\n\n## Install or update"))
        self.assertNotIn("Old", text)

    def test_missing_or_empty_part_is_an_error(self):
        for version in ("2.4", "9.9.9", "2.3.0"):
            with self.subTest(version), self.assertRaises(ValueError):
                release_notes.notes(LOG, version)


if __name__ == "__main__":
    unittest.main()
