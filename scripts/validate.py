#!/usr/bin/env python3
"""Checks of the package. Run: python3 scripts/validate.py

- the open skill format, and the stricter subset that every application accepts;
- every tool, argument and field that a text names against contracts/;
- the settings file: example, schema and the keys the texts use;
- nothing that has no place in a public package.

Rules in words: CONTRIBUTING.md.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build  # noqa: E402

# A strict reader of YAML refuses these in a value without quotes, and the whole skill with it.
NOT_PLAIN = re.compile(r"""^ *[a-z-]+: (?!").*?(?:: | #|:$)|^ *[a-z-]+: [-?:,\[\]{}#&*!|>'%@`]""")
NAME = re.compile(r"^openctem(-[a-z0-9]+)+$")
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
PLACEHOLDER = re.compile(r"\$[0-9A-Z{]|\{\{|!`")
LINK = re.compile(r"\]\(([^)]*)\)")
REFERENCE = re.compile(r"^references/[a-z0-9-]+\.md$")
FENCE = re.compile(r"^```(.*)$", re.M)
BLOCK = re.compile(r"```json\n(.*?)\n```", re.S)
SPAN = re.compile(r"`([^`\n]+)`")
SNAKE = re.compile(r"^[a-z]+(_[a-z]+)+$")
CAMEL = re.compile(r"^[a-z]+([A-Z][a-z]*)+$")
FIELDS = {"name", "description", "license", "compatibility"}
JIRA_WORDS = {"cloudId", "nextPageToken"}
# Holds the example of the settings file: some of its keys are also names of tools.
SETTINGS_FILE = "references/jira-setup.md"


# --- a small part of JSON Schema: what the contracts use --------------------

def check_value(schema, value, at="value"):
    kinds = schema.get("type")
    kinds = [kinds] if isinstance(kinds, str) else kinds or []
    ok = {
        "object": isinstance(value, dict), "array": isinstance(value, list), "string": isinstance(value, str),
        "boolean": isinstance(value, bool), "null": value is None,
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
    }
    if kinds and not any(ok[k] for k in kinds):
        return [f"{at}: {value!r} is not {' or '.join(kinds)}"]
    out = []
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{at}: {value!r} is not one of {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        out.append(f"{at}: {value!r} is not {schema['const']!r}")
    if isinstance(value, str):
        if len(value) > schema.get("maxLength", len(value)) or len(value) < schema.get("minLength", 0):
            out.append(f"{at}: wrong length")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{at}: {value!r} does not match {schema['pattern']}")
    if ok["number"] and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        out.append(f"{at}: {value} is out of range")
    if isinstance(value, list):
        if len(value) > schema.get("maxItems", len(value)) or len(value) < schema.get("minItems", 0):
            out.append(f"{at}: wrong number of entries")
        for i, item in enumerate(value):
            out += check_value(schema.get("items", {}), item, f"{at}[{i}]")
    if isinstance(value, dict):
        known = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{at}: {key} is missing")
        for key, item in value.items():
            if key in known:
                out += check_value(known[key], item, f"{at}.{key}")
            elif isinstance(schema.get("additionalProperties"), dict):
                out += check_value(schema["additionalProperties"], item, f"{at}.{key}")
            elif schema.get("additionalProperties", "properties" not in schema) is False:
                out.append(f"{at}: unknown argument {key}")
    return out


# --- the contracts -----------------------------------------------------------

class Contracts:
    def __init__(self, root):
        ours = json.loads((root / "contracts/openctem-tools.json").read_text(encoding="utf-8"))
        jira = json.loads((root / "contracts/jira-tools.json").read_text(encoding="utf-8"))
        self.schema = json.loads((root / "schemas/ctem-config.schema.json").read_text(encoding="utf-8"))
        self.tools = {t["name"]: t for t in ours["tools"]}
        self.jira = {t["name"]: t for t in jira["tools"]}
        self.camel = set(self.jira) | set(jira["operations"]) | JIRA_WORDS
        self.words = set(ours["words"])
        for t in self.tools.values():
            self.words |= self.argument_names(t["inputSchema"])
        self.settings = config_keys(self.schema)
        self.words |= self.settings

    @staticmethod
    def argument_names(schema):
        out = set()
        for name, sub in schema.get("properties", {}).items():
            out.add(name)
            out |= Contracts.argument_names(sub)
            out |= Contracts.argument_names(sub.get("items", {}))
            out |= {v for v in sub.get("enum", []) if isinstance(v, str)}
        return out

    def call(self, name, args):
        """Problems of one call."""
        if name in self.jira:
            return [f"{name} has no argument {a}" for a in args if a not in self.jira[name]["arguments"]]
        if name not in self.tools:
            return [f"no tool {name}"]
        schema = {"additionalProperties": False, "properties": {}, **self.tools[name]["inputSchema"]}
        return [f"{name}: {p}" for p in check_value(schema, args, "arguments")]


def config_keys(schema):
    out = set()
    for name, sub in schema.get("properties", {}).items():
        out |= {name} | config_keys(sub)
    return out


# --- the skills --------------------------------------------------------------

def check_format(name, files):
    """What breaks the common subset. files: text by path inside the skill."""
    out = []
    try:
        h = build.header(files.get("SKILL.md", ""), name)
    except SystemExit as e:
        return [str(e)]
    unknown = {k for k in h if k not in FIELDS and not k.startswith("metadata.")}
    if unknown:
        out.append(f"header fields {sorted(unknown)}")
    for line in files["SKILL.md"].split("\n---", 1)[0].split("\n"):
        if NOT_PLAIN.search(line):
            out.append(f"{line.split(':')[0].strip()} is not plain YAML: without quotes it holds no ': ' and no ' #'")
    if h.get("name") != name:
        out.append("the name differs from the folder")
    if not NAME.match(name) or len(name) > 64 or "claude" in name or "anthropic" in name:
        out.append("name: openctem- and then a-z, 0-9, single hyphens, at most 64, no reserved word")
    d = h.get("description", "")
    if not 0 < len(d) <= 1024 or set("<>") & set(d):
        out.append("description: 1 to 1024 characters without < and >")
    if len(d.split(". ")[0]) > 200:
        out.append("description: the first sentence says the job in at most 200 characters")
    if "Use when " not in d or "Not for " not in d:
        out.append('description: needs "Use when ..." and "Not for ..."')
    if h.get("license") != build.LICENSE:
        out.append("license")
    if not 0 < len(h.get("compatibility", "")) <= 500:
        out.append("compatibility: 1 to 500 characters")
    for key in ("metadata.version", "metadata.openctem-min-version"):
        if not VERSION.match(h.get(key, "")):
            out.append(f"{key} is not x.y.z")
    if files["SKILL.md"].count("\n") >= 500 or len(files["SKILL.md"]) > 17500:
        out.append("SKILL.md is too long: under 500 lines and 17500 characters")
    linked = set(LINK.findall(files["SKILL.md"]))
    for path, text in files.items():
        if path != "SKILL.md":
            if not REFERENCE.match(path):
                out.append(f"{path}: only SKILL.md and references/*.md")
            elif path not in linked:
                out.append(f"{path}: SKILL.md does not link it, so nobody reads it")
            if LINK.search(text):
                out.append(f"{path}: references link nowhere")
        odd = next((c for c in text if ord(c) > 126 or ord(c) < 32 and c != "\n"), None)
        if odd:
            out.append(f"{path}: {odd!r} is not plain ASCII")
        if PLACEHOLDER.search(text):
            out.append(f"{path}: a placeholder or a command in some applications")
        if any(kind != "json" for kind in FENCE.findall(text)[::2]):
            out.append(f"{path}: a code block that is not json; there is nothing to run")
    for target in linked:
        if target not in files or not REFERENCE.match(target):
            out.append(f"link {target} does not name a file in references/")
    return out


def check_tools(name, files, shared, contracts):
    """What the texts name and the contracts do not have."""
    out = []
    h = build.header(files["SKILL.md"], name)
    named, optional, changes = (h.get("metadata.openctem-" + k, "").split() for k in ("tools", "optional-tools", "changes"))
    own = "\n".join(t.split("\n---\n", 1)[1] if p == "SKILL.md" else t for p, t in files.items() if p not in shared)
    for t in named:
        if t not in contracts.tools:
            out.append(f"openctem-tools names {t}, which does not exist")
        elif contracts.tools[t]["changes"] != (t in changes):
            out.append(f"{t}: openctem-changes and the contract disagree")
        if f"`{t}`" not in own and f'{{"tool": "{t}"' not in own:
            out.append(f"openctem-tools names {t}, the text does not")
    for t in [*optional, *changes]:
        if t not in named:
            out.append(f"{t} is not in openctem-tools")
    if not changes and "Reads only" not in h.get("compatibility", ""):
        out.append('compatibility does not say "Reads only"')
    for path, text in files.items():
        in_shared = path in shared

        def call(tool, args):
            if tool in contracts.tools and tool not in named and not in_shared:
                out.append(f"{path}: calls {tool}, which openctem-tools does not name")
            if tool in contracts.jira and contracts.jira[tool].get("changes") and not changes:
                out.append(f"{path}: {tool} changes data; this skill only reads")
            out.extend(f"{path}: {p}" for p in contracts.call(tool, args))

        last, pos = None, 0
        parts = [(m.start(), m.end(), m[1]) for m in BLOCK.finditer(text)] + [(len(text), len(text), None)]
        for start, end, block in parts:
            for span in SPAN.findall(text[pos:start]):
                if span.startswith('"') and '":' in span:
                    add = json.loads("{" + span + "}")
                    if last and "tool" in last:
                        call(last["tool"], last["arguments"] | add)
                    elif not set(add) <= contracts.words:
                        out.append(f"{path}: `{span}` belongs to no call and no setting")
                elif SNAKE.match(span):
                    if path == SETTINGS_FILE and span in contracts.settings:
                        continue
                    if span in contracts.tools and span not in named and not in_shared:
                        out.append(f"{path}: names {span}, openctem-tools does not")
                    elif span not in contracts.tools and span not in contracts.words:
                        out.append(f"{path}: `{span}` is no tool, argument, field or setting")
                elif CAMEL.match(span) and span not in contracts.camel:
                    out.append(f"{path}: `{span}` is not in contracts/jira-tools.json")
            pos = end
            if block is None:
                continue
            last = json.loads(block)
            if set(last) == {"tool", "arguments"}:
                call(last["tool"], last["arguments"])
                if last["tool"] in ("read_with", "change_with"):
                    inner = last["arguments"]
                    out.extend(f"{path}: {p}" for p in contracts.call(inner["tool"], inner["arguments"]))
            else:
                out.extend(f"{path}: {p}" for p in check_value(contracts.schema, last, "settings"))
    return out


def load(root):
    out = {}
    for name in build.skill_names(root):
        folder = root / "skills" / name
        out[name] = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
                     for p in sorted(folder.rglob("*")) if p.is_file()}
    return out


def check_readme(text):
    out = []
    install = text.split("\n## Install\n")[-1].split("\n## ")[0].split("\n### ")
    for want in ("Claude Code", "Claude on the web and desktop", "Codex", "Cursor", "VS Code and Copilot CLI", "Gemini CLI",
                 "OpenCode", "Kiro", "goose", "Another application that reads the open format"):
        section = next((s for s in install if s.startswith(want + "\n")), "")
        for part in ("openctem.example.com/api/v1/mcp", "Update", "emove"):
            if part not in section:
                out.append(f"README.md, {want}: no {part!r}")
    # A command with a key in it, or a script straight from the internet.
    out += [f"README.md holds {bad!r}" for bad in ("Bearer", "octc_", "oct_", "| sh", "| bash", "--header", "curl") if bad in text]
    return out


def problems(root):
    contracts = Contracts(root)
    shared = {f"references/{p.name}" for p in (root / "knowledge").glob("*.md")}
    out = [f"{f}: out of date, run python3 scripts/build.py" for f in build.stale(root)]
    readme = (root / "README.md").read_text(encoding="utf-8")
    out += check_readme(readme)
    for name, files in load(root).items():
        out += [f"{name}: {p}" for p in check_format(name, files)]
        out += [f"{name}: {p}" for p in check_tools(name, files, shared, contracts)]
        if f"`{name}`" not in readme:
            out.append(f"README.md does not name {name}")
    example = json.loads((root / "schemas/ctem-config.example.json").read_text(encoding="utf-8"))
    out += [f"ctem-config.example.json: {p}" for p in check_value(contracts.schema, example, "settings")]
    cases = json.loads((root / "evals/triggers.json").read_text(encoding="utf-8"))
    for name in build.skill_names(root):
        if sum(c["skill"] == name for c in cases) < 3:
            out.append(f"evals/triggers.json: fewer than 3 sentences for {name}")
    return out


if __name__ == "__main__":
    found = problems(build.ROOT)
    for p in found:
        print(p)
    if found:
        raise SystemExit(f"{len(found)} problems")
    print(f"{len(build.skill_names(build.ROOT))} skills, no problem")
