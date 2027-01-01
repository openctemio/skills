#!/usr/bin/env python3
"""Generated files of the package.

  python3 scripts/build.py              write them
  python3 scripts/build.py --check      fail when one is out of date
  python3 scripts/build.py --zip DIR    also one zip for each skill, and one of the whole package

1. Every text in knowledge/ goes into references/ of the skills that
   knowledge/copies.json names: a skill has to work when it is installed alone.
2. knowledge/place.md goes into every SKILL.md itself, in the section that has its
   heading: a reference is read only when a step asks for it, this always.
3. claude-code/ is the plugin for Claude Code, made from skills/: there every skill
   has the name of the plugin in front, so its own name goes without "openctem-".
4. The package files of the applications, and manifest.json with the checksums.
"""
import argparse
import hashlib
import json
import pathlib
import re
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The version of the package: raise it with every change of a skill.
VERSION = "2.8.0"
NAME = "openctem"
DISPLAY_NAME = "OpenCTEM"
DESCRIPTION = (
    "Skills that show an AI application how to finish the work with security findings in OpenCTEM or Jira: "
    "what needs me today, check every finding, fix them, look into a system or a CVE, write findings and reports."
)
LICENSE = "Apache-2.0"
HOMEPAGE = "https://docs.openctem.io"
REPOSITORY = "https://github.com/openctemio/skills"
# False keeps the address out of every file of the package, because the package is
# handed to people who could not open it. Set it to True when the repository is public.
REPOSITORY_IS_PUBLIC = True
AUTHOR = {"name": "OpenCTEM"}
# The version of the plugin format that the clients' own pages show.
PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"

MANIFEST = "manifest.json"
PLACE = "place.md"
CLAUDE = "claude-code"
FIELD = re.compile(r'^(  )?([a-z-]+): "?(.*?)"?$')


def text_of(value):
    return json.dumps(value, indent=2, ensure_ascii=True) + "\n"


def header(text, where="SKILL.md"):
    """The fields of a SKILL.md header, those of metadata as metadata.<key>."""
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise SystemExit(f"{where}: no header between two --- lines")
    out = {}
    for line in lines[1 : lines.index("---", 1)]:
        if line == "metadata:":
            continue
        m = FIELD.match(line)
        if not m:
            raise SystemExit(f"{where}: cannot read the header line {line!r}")
        key = ("metadata." if m[1] else "") + m[2]
        if key in out:
            raise SystemExit(f"{where}: {key} is there twice")
        out[key] = m[3]
    return out


def skill_names(root):
    names = sorted(p.parent.name for p in (root / "skills").glob("*/SKILL.md"))
    if not names:
        raise SystemExit(f"{root}: no skill found")
    return names


def copies(root):
    """The copied texts by path."""
    names = skill_names(root)
    plan = json.loads((root / "knowledge/copies.json").read_text(encoding="utf-8"))
    sources = {p.name for p in (root / "knowledge").glob("*.md")} - {PLACE}
    if sources != set(plan):
        raise SystemExit(f"knowledge/copies.json and knowledge/ differ: {sorted(sources ^ set(plan))}")
    out = {}
    for name, targets in plan.items():
        text = (root / "knowledge" / name).read_text(encoding="utf-8")
        for skill in names if targets == ["*"] else targets:
            if skill not in names:
                raise SystemExit(f"knowledge/copies.json: no skill {skill}")
            out[f"skills/{skill}/references/{name}"] = text
    return out


def bodies(root):
    """Every SKILL.md by path, with the section about the place as knowledge/place.md has it."""
    section = (root / "knowledge" / PLACE).read_text(encoding="utf-8")
    title = section.split("\n")[0] + "\n"
    out = {}
    for name in skill_names(root):
        path = f"skills/{name}/SKILL.md"
        text = (root / path).read_text(encoding="utf-8")
        before, found, after = text.partition("\n" + title)
        if not found or "\n" + title in after or "\n## " not in after:
            raise SystemExit(f"{path}: needs the section {title.strip()!r} once, with another one after it")
        out[path] = f"{before}\n{section}\n## " + after.split("\n## ", 1)[1]
    return out


def claude_files(root, files):
    """The plugin for Claude Code, from the texts of skills/ in files.

    Another skill is named as Claude Code calls it. A line about get_guide keeps the
    names: the server knows only the long ones. metadata.internal keeps installers
    that search a repository for skills from listing each one twice.
    """
    names = skill_names(root)
    other = re.compile("`(" + "|".join(names) + ")`")
    out = {f"{CLAUDE}/LICENSE": (root / "LICENSE").read_text(encoding="utf-8")}
    for path, text in files.items():
        _, name, rest = path.split("/", 2)
        short = name.removeprefix(NAME + "-")
        lines = [s if "get_guide" in s else other.sub(lambda m: f"`{NAME}:{m[1].removeprefix(NAME + '-')}`", s) for s in text.split("\n")]
        text = "\n".join(lines)
        if rest == "SKILL.md":
            # A header that is wrong in another way is for validate.py to name.
            text = text.replace(f"\nname: {name}\n", f"\nname: {short}\n", 1)
            text = text.replace("\nmetadata:\n", "\nmetadata:\n  internal: true\n", 1)
        out[f"{CLAUDE}/skills/{short}/{rest}"] = text
    return out


def plugin_files():
    common = {"name": NAME, "version": VERSION, "description": DESCRIPTION}
    about = {"author": AUTHOR, "homepage": HOMEPAGE} | ({"repository": REPOSITORY} if REPOSITORY_IS_PUBLIC else {}) | {"license": LICENSE}
    return {
        # Open plugin format: Codex, Copilot CLI, Cursor, VS Code and others.
        "plugin.json": text_of({"$schema": PLUGIN_SCHEMA, **common, **about}),
        # Claude Code installs the folder claude-code/, with the short names.
        f"{CLAUDE}/.claude-plugin/plugin.json": text_of({**common, **about}),
        # Claude on the web takes this whole folder as a plugin, with skills/.
        ".claude-plugin/plugin.json": text_of({**common, **about}),
        ".claude-plugin/marketplace.json": text_of({
            "name": NAME,
            "description": DESCRIPTION,
            "owner": AUTHOR,
            "plugins": [{"name": NAME, "source": f"./{CLAUDE}", "description": DESCRIPTION}],
        }),
        # Copilot CLI looks here before .claude-plugin/. It has no name in front: skills/.
        ".github/plugin/marketplace.json": text_of({
            "name": NAME,
            "description": DESCRIPTION,
            "owner": AUTHOR,
            "plugins": [{"name": NAME, "source": "./", "description": DESCRIPTION}],
        }),
        # Codex: the same, in its own marketplace file.
        ".agents/plugins/marketplace.json": text_of({
            "name": NAME,
            "interface": {"displayName": DISPLAY_NAME},
            "plugins": [{
                "name": NAME,
                "source": {"source": "local", "path": "./"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Security",
            }],
        }),
        # Gemini CLI: an extension; it finds the skills in skills/.
        "gemini-extension.json": text_of(common),
    }


def render(root):
    """Every generated file by path, the manifest last."""
    out = copies(root) | bodies(root) | plugin_files()
    package = {name: (root / name).read_bytes() for name in ("LICENSE", "README.md")}
    for path in sorted((root / "skills").rglob("*")):
        if path.is_file():
            package[path.relative_to(root).as_posix()] = path.read_bytes()
    package.update({name: text.encode() for name, text in out.items()})
    made = claude_files(root, {n: d.decode() for n, d in package.items() if n.startswith("skills/")})
    out |= made
    package.update({name: text.encode() for name, text in made.items()})
    skills = []
    for name in skill_names(root):
        h = header(package[f"skills/{name}/SKILL.md"].decode(), name)
        skills.append({
            "name": h["name"],
            "version": h["metadata.version"],
            "openctem_min_version": h["metadata.openctem-min-version"],
            "description": h["description"].split(". ")[0] + ".",
        })
    out[MANIFEST] = text_of({
        "name": NAME,
        "version": VERSION,
        "license": LICENSE,
        "skills": skills,
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(package.items())},
    })
    return out


def stale(root):
    out = []
    for name, text in render(root).items():
        path = root / name
        if not path.is_file() or path.read_bytes() != text.encode():
            out.append(name)
    return out + leftovers(root)


def leftovers(root):
    """Files in claude-code/ that no skill makes any more, as after a rename."""
    made = render(root)
    return sorted(n for p in (root / CLAUDE).rglob("*") if p.is_file() and (n := p.relative_to(root).as_posix()) not in made)


def write(root):
    old = stale(root)
    for name in leftovers(root):
        (root / name).unlink()
    for name, text in render(root).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return old


def package_files(root):
    return [*json.loads((root / MANIFEST).read_text(encoding="utf-8"))["files"], MANIFEST]


def zips(root, target):
    """The same files give the same bytes."""
    target.mkdir(parents=True, exist_ok=True)

    def pack(path, prefix, folder):
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name in sorted(package_files(root)):
                if name.startswith(prefix):
                    info = zipfile.ZipInfo(f"{folder}/{name[len(prefix):]}", (2026, 1, 1, 0, 0, 0))
                    info.external_attr = 0o644 << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, (root / name).read_bytes())

    pack(target / f"openctem-skills-{VERSION}.zip", "", "openctem-skills")
    for name in skill_names(root):
        pack(target / f"{name}.zip", f"skills/{name}/", name)


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--check", action="store_true")
    args.add_argument("--zip", type=pathlib.Path, metavar="DIR")
    a = args.parse_args()
    if a.check:
        old = stale(ROOT)
        if old:
            raise SystemExit("out of date: " + ", ".join(old) + ". Run python3 scripts/build.py")
    else:
        print("wrote " + (", ".join(write(ROOT)) or "nothing new"))
    if a.zip:
        zips(ROOT, a.zip)


if __name__ == "__main__":
    main()
