#!/usr/bin/env python3
"""Print the release notes of one version: its part of CHANGELOG.md and how to install."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

INSTALL = """## Install or update

In Claude Code:

```sh
claude plugin marketplace add openctemio/skills
claude plugin install openctem@openctem
```

Already installed: `claude plugin marketplace update openctem`, then `claude plugin update openctem@openctem`. \
Other applications are in the [README](https://github.com/openctemio/skills#install).
"""


def notes(changelog: str, version: str) -> str:
    """The text under "## <version>", without the heading. No such part, or an empty one, is an error."""
    lines, inside = [], False
    for line in changelog.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == version
        elif inside:
            lines.append(line)
    text = "\n".join(lines).strip()
    if not text:
        raise ValueError(f"CHANGELOG.md has no text for {version}")
    return f"{text}\n\n{INSTALL}"


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: release_notes.py vX.Y.Z", file=sys.stderr)
        return 2
    try:
        print(notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), sys.argv[1].removeprefix("v")), end="")
    except ValueError as err:
        print(err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
