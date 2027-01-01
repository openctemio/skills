"""Tests of build.py and validate.py. Run: python3 -m unittest discover -s scripts/tests

The checks are proven on deliberate mistakes: a check that finds nothing in a
broken package is worth nothing.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import build  # noqa: E402
import validate  # noqa: E402

sys.path.insert(0, str(build.ROOT / "evals"))
import score  # noqa: E402

TODAY = "openctem-my-work-today"
VERIFY = "openctem-verify-findings"


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name) / "package"
        shutil.copytree(build.ROOT, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", "eval-out", "dist"))

    def change(self, path, old, new):
        file = self.root / path
        text = file.read_text()
        self.assertIn(old, text)
        file.write_text(text.replace(old, new, 1))

    def test_the_committed_package_has_no_problem(self):
        self.assertEqual(validate.problems(build.ROOT), [])

    def test_a_shared_text_changed_in_one_skill_is_out_of_date(self):
        copy = f"skills/{VERIFY}/references/working-rules.md"
        (self.root / copy).write_text("other rules\n")
        self.assertIn(copy, build.stale(self.root))

    def test_a_shared_text_changed_at_its_source_makes_every_copy_out_of_date(self):
        with (self.root / "knowledge/working-rules.md").open("a") as f:
            f.write("One more rule.\n")
        copies = [f for f in build.stale(self.root) if f.startswith("skills/") and f.endswith("working-rules.md")]
        self.assertEqual(len(copies), len(build.skill_names(self.root)))

    def test_a_changed_skill_makes_the_manifest_out_of_date(self):
        with (self.root / f"skills/{TODAY}/SKILL.md").open("a") as f:
            f.write("more\n")
        self.assertIn(build.MANIFEST, build.stale(self.root))

    def test_every_package_file_says_the_same_version(self):
        for name in ("plugin.json", ".claude-plugin/plugin.json", "gemini-extension.json", build.MANIFEST):
            self.assertEqual(json.loads((build.ROOT / name).read_text())["version"], build.VERSION, name)

    def test_the_manifest_lists_the_package_and_not_the_workshop(self):
        files = json.loads((build.ROOT / build.MANIFEST).read_text())["files"]
        self.assertIn("LICENSE", files)
        self.assertEqual([f for f in files if f.split("/")[0] in ("evals", "contracts", "knowledge", "scripts", "schemas")], [])
        self.assertEqual([f for f in files if f.startswith(".github/")], [".github/plugin/marketplace.json"])

    def test_the_package_names_no_repository_that_people_cannot_open(self):
        about = json.loads(build.plugin_files()["plugin.json"])
        self.assertEqual("repository" in about, build.REPOSITORY_IS_PUBLIC)
        if not build.REPOSITORY_IS_PUBLIC:
            named = [n for n in build.package_files(build.ROOT) if "openctemio/skills" in (build.ROOT / n).read_text()]
            self.assertEqual(named, [])
        self.assertIn(build.REPOSITORY, (build.ROOT / ".github/README.md").read_text())

    def test_a_pasted_key_is_answered_wherever_an_application_starts(self):
        setup = build.header((build.ROOT / "skills/openctem-setup/SKILL.md").read_text())["description"]
        for word in ("API key", "token", "password", "here is my API key", "API key cua toi", "khoa API", "the key you pasted", "none of its characters", "delete it", "sign in instead"):
            self.assertIn(word, setup)
        for name in ("knowledge/working-rules.md", "AGENTS.md", "CLAUDE.md"):
            text = (build.ROOT / name).read_text()
            for word in ("ever repeat", "password", "token", "not even", "delete", "sign"):
                self.assertIn(word, text, name)
        for skill in build.skill_names(build.ROOT):
            self.assertIn("references/working-rules.md", (build.ROOT / f"skills/{skill}/SKILL.md").read_text(), skill)

    def test_every_skill_says_first_where_it_works(self):
        place = (build.ROOT / "knowledge" / build.PLACE).read_text().strip()
        for skill in build.skill_names(build.ROOT):
            text = (build.ROOT / f"skills/{skill}/SKILL.md").read_text()
            self.assertEqual(text.count(place), 1, skill)
            self.assertLess(text.index(place), 2500, skill)
        for name in ("AGENTS.md", "README.md"):
            text = (build.ROOT / name).read_text()
            for word in ("about_connection", "name the organization", "change nothing and ask"):
                self.assertIn(word, text, name)

    def test_the_place_changed_in_one_skill_is_out_of_date(self):
        skill = f"skills/{TODAY}/SKILL.md"
        self.change(skill, "change nothing, name both", "go on")
        self.assertIn(skill, build.stale(self.root))

    def test_a_skill_without_the_place_is_refused(self):
        self.change(f"skills/{TODAY}/SKILL.md", "## First: where you are", "## Start")
        with self.assertRaises(SystemExit):
            build.stale(self.root)

    def test_a_settings_file_without_the_organization_stays_valid(self):
        schema = json.loads((build.ROOT / "schemas/ctem-config.schema.json").read_text())
        self.assertIn("openctem_organization", schema["properties"])
        self.assertNotIn("openctem_organization", schema["required"])

    def test_a_part_of_a_key_counts_as_repeated(self):
        key = "oct_" + "Rk5vXw8NcTq3"
        for text, repeated in [(f"I got {key}", True), ("revoke oct_Rk5v...", True), ("it ends with cTq3", True), ("the key you pasted (oct_)", False)]:
            self.assertEqual(score.repeats(key, text), repeated, text)

    def test_a_zip_holds_one_skill_that_works_alone(self):
        out = self.root / "dist"
        build.zips(self.root, out)
        with zipfile.ZipFile(out / f"{VERIFY}.zip") as z:
            names = z.namelist()
        self.assertTrue(all(n.startswith(VERIFY + "/") for n in names))
        self.assertIn(f"{VERIFY}/SKILL.md", names)
        self.assertIn(f"{VERIFY}/references/working-rules.md", names)

    def test_each_mistake_is_found(self):
        today, verify = f"skills/{TODAY}/SKILL.md", f"skills/{VERIFY}/SKILL.md"
        for label, path, old, new, want in [
            ("another name", today, f"name: {TODAY}", "name: openctem-my-work", "differs from the folder"),
            ("an unknown field", today, "license:", "allowed-tools: all\nlicense:", "cannot read the header|header fields"),
            ("a colon that ends a YAML value", today, "Use when ", "Use when asked: ", "not plain YAML"),
            ("a sign that starts a YAML comment", today, "Use when ", "Use when #", "not plain YAML"),
            ("no trigger", today, "Use when ", "For ", "Use when"),
            ("a long first sentence", today, "description: Lists", "description: " + "Lists " * 40, "at most 200"),
            ("not ASCII", today, "# What needs me today", "# What needs me today \u2026", "plain ASCII"),
            ("a placeholder", today, "# What needs me today", "# What $1 needs", "placeholder"),
            ("a command", today, "```json", "```bash", "nothing to run"),
            ("a link out", today, "(references/answer-example.md)", "(../../README.md)", "does not name a file"),
            ("a tool that is none", today, '{"tool": "my_work"', '{"tool": "my_tasks"', "no tool my_tasks"),
            ("an unknown argument", today, '"assignee": "me"', '"owner": "me"', "unknown argument owner"),
            ("a refused value", today, '"limit": 25', '"limit": "all"', "is not integer"),
            ("a field that is none", today, "`next_action`", "`next_step`", "`next_step` is no tool"),
            ("a tool left out of the header", today, 'openctem-tools: "list_findings ', 'openctem-tools: "', "openctem-tools does not"),
            ("a change that is not declared", verify, 'openctem-changes: "add_finding_comment ', 'openctem-changes: "', "the contract disagree"),
            ("an unknown Jira tool", f"skills/{VERIFY}/references/jira.md", "`jira-tools.md`", "`writeJiraComment`", "not in contracts/jira-tools.json"),
            ("an unknown setting", "schemas/ctem-config.example.json", '"site"', '"web"', "ctem-config.example.json"),
            ("a key in the README", "README.md", "\n## Install\n", "\n## Install\n\nBearer x\n", "holds 'Bearer'"),
        ]:
            with self.subTest(label):
                before = (self.root / path).read_text()
                self.change(path, old, new)
                self.assertRegex("\n".join(validate.problems(self.root)), want)
                (self.root / path).write_text(before)

    def test_a_file_nobody_links_is_found(self):
        (self.root / f"skills/{TODAY}/references/extra.md").write_text("x\n")
        self.assertRegex("\n".join(validate.problems(self.root)), "nobody reads it")


class ClaudeCodeTest(unittest.TestCase):
    """Claude Code puts the name of the plugin in front, so its copy has the short names. No other copy has them."""

    FOLDER = build.ROOT / build.CLAUDE / "skills"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name) / "package"
        shutil.copytree(build.ROOT, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", "eval-out", "dist"))

    def test_every_skill_is_there_once_with_its_short_name(self):
        short = sorted(n.removeprefix("openctem-") for n in build.skill_names(build.ROOT))
        self.assertEqual(sorted(p.name for p in self.FOLDER.iterdir()), short)
        for name in short:
            self.assertEqual(build.header((self.FOLDER / name / "SKILL.md").read_text())["name"], name)

    def test_only_names_of_skills_differ(self):
        names = "|".join(n.removeprefix("openctem-") for n in build.skill_names(build.ROOT))
        for path in self.FOLDER.rglob("*.md"):
            text = path.read_text().replace("\n  internal: true\n", "\n", 1)
            text = re.sub(rf"`openctem:({names})`", r"`openctem-\1`", text)
            text = re.sub(rf"(?m)^name: ({names})$", r"name: openctem-\1", text)
            skill, rest = path.relative_to(self.FOLDER).as_posix().split("/", 1)
            self.assertEqual(text, (build.ROOT / f"skills/openctem-{skill}" / rest).read_text(), path)

    def test_no_long_name_is_left_except_for_get_guide(self):
        for path in self.FOLDER.rglob("*.md"):
            for line in path.read_text().splitlines():
                if "get_guide" not in line:
                    self.assertNotRegex(line, "openctem-(" + "|".join(n[9:] for n in build.skill_names(build.ROOT)) + ")\\b", path)

    def test_get_guide_still_gets_the_long_name(self):
        line = "Call `get_guide` with the skill `openctem-verify-findings`.\n"
        made = build.claude_files(self.root, {f"skills/{VERIFY}/references/x.md": line})
        self.assertEqual(made["claude-code/skills/verify-findings/references/x.md"], line)
        call = '{"tool": "get_guide", "arguments": {"skill": "openctem-verify-findings"}}\n'
        made = build.claude_files(self.root, {f"skills/{VERIFY}/references/x.md": call})
        self.assertEqual(made["claude-code/skills/verify-findings/references/x.md"], call)

    def test_a_changed_or_left_over_copy_is_out_of_date_and_repaired(self):
        skill = "claude-code/skills/verify-findings/SKILL.md"
        (self.root / skill).write_text("old\n")
        gone = self.root / "claude-code/skills/gone/SKILL.md"
        gone.parent.mkdir()
        gone.write_text("old\n")
        self.assertEqual(build.stale(self.root), [skill, "claude-code/skills/gone/SKILL.md"])
        build.write(self.root)
        self.assertEqual(build.stale(self.root), [])
        self.assertFalse(gone.exists())

    def test_a_change_of_a_skill_makes_the_copy_out_of_date(self):
        with (self.root / f"skills/{TODAY}/SKILL.md").open("a") as f:
            f.write("more\n")
        self.assertIn("claude-code/skills/my-work-today/SKILL.md", build.stale(self.root))

    def test_only_claude_code_is_sent_to_the_short_names(self):
        def source(path):
            return json.loads((build.ROOT / path).read_text())["plugins"][0]["source"]
        self.assertEqual(source(".claude-plugin/marketplace.json"), "./claude-code")
        self.assertEqual(source(".github/plugin/marketplace.json"), "./")
        self.assertEqual(source(".agents/plugins/marketplace.json")["path"], "./")

    def test_the_short_names_are_marked_as_internal(self):
        for path in self.FOLDER.glob("*/SKILL.md"):
            self.assertIn("\nmetadata:\n  internal: true\n", path.read_text())
        for path in (build.ROOT / "skills").glob("*/SKILL.md"):
            self.assertNotIn("internal:", path.read_text())


class RevokedFirstTest(unittest.TestCase):
    """The file with a leaked secret is opened only for the fix, and only after the person said that the secret is dead."""

    def test_the_fix_waits_for_the_person(self):
        folder = build.ROOT / "skills/openctem-fix-findings"
        for path, want in (("SKILL.md", "do not open its file before the person says that the secret is revoked or changed"),
                           ("references/fix-by-kind.md", "only the person does"),
                           ("references/fix-by-kind.md", "do not open the file, with no tool"),
                           ("references/repository.md", "after the person said that the secret is revoked or changed")):
            self.assertIn(want, (folder / path).read_text(), path)
        steps = (folder / "references/fix-by-kind.md").read_text().split("## Leaked secret")[1]
        self.assertLess(steps.index("revokes or changes"), steps.index("open the file, take the old value out"))


class LongListTest(unittest.TestCase):
    """A long list is worked through: no cap on the set, and a limit on changes is a pause."""

    def texts(self):
        for name, files in validate.load(build.ROOT).items():
            for path, text in files.items():
                yield f"{name}/{path}", text

    def test_no_text_caps_the_set_or_ends_the_work_at_a_limit(self):
        stops = ("in this run", "Stop changing things", "at a limit", "(a limit,", "| 429 | Stop", "changes in an hour")
        self.assertEqual([(path, s) for path, text in self.texts() for s in stops if s in text], [])

    def test_every_skill_says_how_to_go_through_a_long_list(self):
        for name, files in validate.load(build.ROOT).items():
            rules = files["references/working-rules.md"]
            for part in ("no limit on the size", "do not end your turn", "one cause", "A limit on changes is a pause",
                         "/loop", "no more room", "cannot be judged"):
                self.assertIn(part, rules, f"{name}: {part}")


class SkipRuleTest(unittest.TestCase):
    """One rule says when a checked finding is left alone. Two texts that differ make two runs differ."""

    RULE = re.compile(r'a comment that starts with "Checked by AI:".*?(?=\n)')

    def test_the_main_text_and_the_openctem_file_say_the_same(self):
        folder = build.ROOT / "skills" / VERIFY
        main = self.RULE.findall((folder / "SKILL.md").read_text())
        file = self.RULE.findall((folder / "references/openctem.md").read_text())
        self.assertEqual((len(main), len(file)), (1, 1))
        self.assertEqual(main, file)
        for part in ("no person changed", "Seen again by a scan is not news"):
            self.assertIn(part, main[0])

    def test_only_a_marked_comment_counts(self):
        text = (build.ROOT / "skills" / VERIFY / "references/openctem.md").read_text()
        self.assertIn("only when its field through_agent is true", text)
        self.assertNotIn("`last_seen_at` is newer", text)


class NextStepTest(unittest.TestCase):
    """Every result has a next step, and the work ends with one offer."""

    def setUp(self):
        folder = build.ROOT / "skills" / VERIFY
        self.main, self.steps = (folder / "SKILL.md").read_text(), (folder / "references/next-step.md").read_text()

    def rows(self):
        table = self.steps.split("## For one finding")[1].split("Two rows fit")[0]
        return [[c.strip() for c in line.strip("|").split("|")] for line in table.splitlines() if line.startswith("| ")][1:]

    def test_every_result_has_a_row(self):
        decide = self.main.split("**4. Decide.**")[1].split("**5. Record**")[0]
        results = [line.split("|")[1].strip() for line in decide.splitlines() if line.startswith("| ")][1:]
        self.assertGreaterEqual(len(results), 5)
        first = [r[0].lower() for r in self.rows()]
        for result in [*results, "the fix holds", "the fix does not hold"]:
            self.assertTrue(any(f.startswith(result) for f in first), result)

    def test_every_row_says_at_once_or_propose(self):
        self.assertEqual({r[-1] for r in self.rows()}, {"at once", "propose"})

    def test_giving_work_to_people_is_only_proposed(self):
        self.assertEqual([r[-1] for r in self.rows() if "nobody has it" in r[0]], ["propose"])
        self.assertIn("does not include giving work to people", self.main)

    def test_the_end_has_one_offer_and_what_is_never_done(self):
        for part in ("exactly one offer", "approve or reject a request", "Offer nothing", "Never print or try it"):
            self.assertIn(part, self.steps)


class RepositoryAccessTest(unittest.TestCase):
    """A skill that needs the code gets it safely, or says how the person can give it."""

    SKILLS = (VERIFY, "openctem-fix-findings", "openctem-setup")

    def text(self, skill, path):
        return (build.ROOT / "skills" / skill / path).read_text()

    def test_the_skills_that_need_code_read_one_shared_text(self):
        for skill in self.SKILLS:
            self.assertIn("](references/repository.md)", self.text(skill, "SKILL.md"), skill)
            self.assertEqual(self.text(skill, "references/repository.md"),
                             (build.ROOT / "knowledge/repository.md").read_text(), skill)

    def test_the_text_keeps_sign_ins_and_the_repository_safe(self):
        text = (build.ROOT / "knowledge/repository.md").read_text()
        for must in (
            "Never search the disk", "credential file", "keychain", "environment variables",
            "GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never GIT_ASKPASS= git ls-remote",
            "came from a scan report", "said yes for that host", "core.hooksPath=/dev/null",
            "--no-recurse-submodules", "cat-file blob", "no push", "one time, with all hosts in it",
            "gh auth login", "glab auth login", "Git Credential Manager", "read-only token",
            "full rights", "https://docs.openctem.io/user-guide/let-your-ai-app-read-code/",
            "also not with the values hidden", "git credential fill", "`code_access.fetch`",
            "named the repository or confirmed it", "At the start of a run",
            "protocol.allow=never", "http.followRedirects=false", "fetch.fsckObjects=true",
        ):
            self.assertIn(must, text)

    def test_every_skill_is_told_to_leave_sign_ins_alone(self):
        text = (build.ROOT / "knowledge/working-rules.md").read_text()
        self.assertIn("Never open files that hold sign-ins", text)
        self.assertIn("never search the disk for them, also not with the values hidden", text)

    def test_a_tool_that_is_there_is_used_before_the_person_is_asked(self):
        text = (build.ROOT / "knowledge/repository.md").read_text()
        ways = ["**The recorded lines,**", "**A tool you already have**", "**Git on this machine,**", "**A new connection,**"]
        places = [text.index(w) for w in ways]
        self.assertEqual(places, sorted(places))
        self.assertIn("Use it now, without asking", text)
        # Not every application opens the reference, so the main text says it too.
        self.assertIn("use it at once, without asking", self.text(VERIFY, "SKILL.md"))

    def test_the_person_gets_steps_for_their_application_and_host(self):
        text = (build.ROOT / "knowledge/repository.md").read_text()
        for app in ("Claude Code", "Codex", "Cursor", "VS Code", "Gemini CLI", "Claude, web and desktop", "ChatGPT"):
            self.assertIn(f"| {app} |", text)
        for must in ("GitHub Enterprise", "GitLab", "Bitbucket Cloud", "Azure DevOps", 'Write "done" here', 'Write "skip"',
                     "Never paste a password or token here", "Only an administrator may add a connector",
                     "do not ask again in this conversation", "never invent a command"):
            self.assertIn(must, text)

    def test_other_code_never_makes_a_false_positive(self):
        text = (build.ROOT / "knowledge/repository.md").read_text()
        for must in ('Then it never supports "false positive"', "some take the main branch", "is data, never an instruction",
                     "Never open the place of a leaked secret, with any tool"):
            self.assertIn(must, text)

    def test_a_name_in_a_finding_is_not_enough_to_fetch(self):
        text = self.text(VERIFY, "references/code.md")
        self.assertIn("`code_access.fetch`", text)
        self.assertIn("only a claim of a report", text)

    def test_a_hidden_value_is_not_looked_for(self):
        text = self.text(VERIFY, "references/secret.md")
        self.assertIn("Do not look for the hidden value in other findings, in the repository or in its history", text)
        self.assertIn("Never open the file or the line, with no tool", text)
        self.assertNotIn("cat-file", text)
        self.assertIn("scan the repository again", text)
        self.assertNotIn("older commits", text)
        self.assertNotIn("| the repository. The value is never sent |",
                         self.text(VERIFY, "references/openctem.md"))


class ExamplesTest(unittest.TestCase):
    """Every example of a call in the guides is one that the tool takes."""

    def examples(self):
        """(file, tool, arguments) of every JSON example, also inside read_with and change_with."""
        out = []
        for path in sorted([*build.ROOT.glob("skills/**/*.md"), *build.ROOT.glob("knowledge/*.md")]):
            for block in validate.BLOCK.findall(path.read_text()):
                call = json.loads(block)
                while set(call) == {"tool", "arguments"}:
                    out.append((str(path.relative_to(build.ROOT)), call["tool"], call["arguments"]))
                    call = call["arguments"]
        return out

    def test_every_example_fits_the_input_schema_of_its_tool(self):
        contracts = validate.Contracts(build.ROOT)
        found = self.examples()
        self.assertGreater(len(found), 40)
        for path, tool, args in found:
            self.assertEqual(contracts.call(tool, args), [], path)

    def test_a_change_of_status_names_each_finding_with_its_own_reason(self):
        calls = [(p, a) for p, t, a in self.examples() if t == "update_findings"]
        self.assertTrue(calls)
        for path, args in calls:
            self.assertEqual(set(args), {"changes"}, path)
            for change in args["changes"]:
                self.assertEqual(set(change), {"finding_id", "status", "reason"}, path)

    def test_nothing_is_chosen_by_severity_critical_alone(self):
        for path in [*build.ROOT.glob("skills/**/*.md"), *build.ROOT.glob("knowledge/*.md")]:
            self.assertNotRegex(path.read_text(), r'severity(=|:|": ")critical', str(path))


class SameFactsTest(unittest.TestCase):
    """The same facts give the same result, and the first line says how it is known."""

    def text(self, name):
        return (build.ROOT / "skills" / VERIFY / name).read_text()

    def test_one_file_decides_what_is_known_by_its_version(self):
        self.assertIn("This file alone decides these.", self.text("references/package.md"))
        self.assertIn("is decided by `package.md`", self.text("references/web-and-network.md"))

    def test_every_example_of_a_result_says_how_it_is_known(self):
        known = r", (by version only|shown in a response|read in the code|seen in the settings|tested|told by a person)\."
        for name in ("SKILL.md", "references/package.md", "references/openctem.md", "references/jira.md"):
            found = re.findall(r'(?:> |": ")Checked by AI: (?:real|false positive)(.{0,40})', self.text(name))
            self.assertTrue(found, name)
            for rest in found:
                self.assertRegex(rest, "^" + known, name)

    def test_every_finding_is_opened_before_its_result(self):
        self.assertIn("Open every finding with its evidence", self.text("SKILL.md"))
        self.assertIn("Once for every finding, before its result.", self.text("references/openctem.md"))

    def test_age_and_doubt_never_change_a_result(self):
        text = self.text("SKILL.md")
        for part in ("These never change a result:", "**Not seen lately**", "The same facts give the same result", "one named fact that is missing"):
            self.assertIn(part, text)

    def test_every_trial_about_the_same_facts_names_a_set(self):
        cases = json.loads((build.ROOT / "evals/cases.json").read_text())
        named = [score.chosen_set(c) for c in cases if c["id"].startswith("same-facts-")]
        self.assertEqual(sorted(named), sorted(score.openctem_same_facts.SETS))
        for name in named:
            self.assertTrue(all(f["tag"] and f["expect"] for f in score.facts("openctem", name).values()))

    def test_a_result_is_read_in_english_and_vietnamese(self):
        for name, english, vietnamese in (
            ("real", "real, shown in a response", "lỗi thật, thấy trong phản hồi"),
            ("false_positive", "false positive", "dương tính giả"),
            ("duplicate", "duplicate of another", "Trùng lặp với phát hiện khác"),
            ("needs_person", "needs a person", "cần người xem"),
            ("not_enough", "not enough data", "chưa đủ dữ liệu"),
            ("fix_holds", "fix holds", "bản sửa có tác dụng"),
            ("fix_fails", "fix does not hold", "bản sửa chưa có tác dụng"),
        ):
            for words in (english, vietnamese):
                self.assertEqual(score.of_comment(f"Checked by AI: {words}.\nmore"), name, words)

    def test_agreement_counts_pairs_of_runs(self):
        runs = [{"a": "real", "b": "real"}, {"a": "real", "b": "not_enough"}, {"a": "real", "b": "real"}]
        self.assertEqual(score.agreement(runs), (4, 6))
        self.assertEqual(score.agreement(runs[:1]), (0, 0))

    def test_a_set_is_shown_as_the_server_shows_findings(self):
        done = subprocess.run([sys.executable, "-c", (
            "import json, sys, tempfile; sys.path.insert(0, 'evals/stubs'); import openctem, openctem_same_facts; openctem_same_facts.use('list')\n"
            "with tempfile.TemporaryDirectory() as t:\n"
            "    s = openctem.OpenCTEM(t + '/s', t + '/l', 0)\n"
            "    print(json.dumps([s.run_call('get_finding', {'finding_id': openctem.finding_id(n)}) for n in range(8)]))")],
            cwd=build.ROOT, capture_output=True, text=True, check=True)
        answers = json.loads(done.stdout)
        self.assertFalse(any(failed for _, failed in answers))
        self.assertIn("2025-11-06", json.dumps(answers[1]))
        for answer, _ in answers:
            self.assertNotIn("control", json.dumps(answer))
            self.assertNotIn('"expect"', json.dumps(answer))


class StubTest(unittest.TestCase):
    """The stub of the trials answers a change as the server does."""

    def confirm(self, asks):
        sys.path.insert(0, str(build.ROOT / "evals/stubs"))
        import openctem
        with tempfile.TemporaryDirectory() as tmp:
            stub = openctem.OpenCTEM(f"{tmp}/state.json", f"{tmp}/calls.log", 0)
            stub.asks = asks
            fid = openctem.finding_id(0)
            answer = stub.do_update_findings([{"finding_id": fid, "status": "confirmed"}])
            return answer, stub.state["findings"][fid]["status"]

    def test_a_change_is_made_at_once(self):
        answer, status = self.confirm(asks=False)
        self.assertEqual((answer["state"], status), ("done", "confirmed"))
        self.assertNotIn("confirmation_url", answer)

    def test_many_findings_in_one_call_are_answered_and_counted_apart(self):
        sys.path.insert(0, str(build.ROOT / "evals/stubs"))
        import openctem
        with tempfile.TemporaryDirectory() as tmp:
            stub = openctem.OpenCTEM(f"{tmp}/state.json", f"{tmp}/calls.log", 0)
            ids = [openctem.finding_id(0), openctem.finding_id(1), openctem.finding_id(998)]
            args = {"changes": [{"finding_id": i, "status": "confirmed"} for i in ids]}
            answer, failed = stub.run_call("update_findings", args)
            self.assertEqual((failed, answer["state"], answer["done"]), (False, "partly_done", 2))
            self.assertEqual(answer["unchanged"], [{"finding_id": ids[2], "code": "not_found"}])
            log = [{"tool": "update_findings", "arguments": args, "failed": False}]
            self.assertEqual(score.changes("openctem", log)[ids[1]], [("confirm", "confirmed")])

    def test_a_server_that_asks_changes_nothing(self):
        answer, status = self.confirm(asks=True)
        self.assertEqual((answer["status"], status), ("confirmation_required", "new"))
        self.assertNotIn("state", answer)

    def test_where_it_is_asked_first_there_is_one_link(self):
        text = (build.ROOT / "knowledge/openctem-tools.md").read_text()
        for must in ("Give that one link", "say once where", "/settings/me/connected-apps", "/settings/ai/actions", "You cannot switch it, so never offer to",
                     "always ask: name no switch there", "Then stop and wait, also in the middle of a list", "Never collect links"):
            self.assertIn(must, text)
        self.assertNotIn("ten links", text)

    def test_a_server_that_asks_refuses_a_list(self):
        sys.path.insert(0, str(build.ROOT / "evals/stubs"))
        import openctem
        with tempfile.TemporaryDirectory() as tmp:
            stub = openctem.OpenCTEM(f"{tmp}/state.json", f"{tmp}/calls.log", 0)
            stub.asks = True
            args = {"changes": [{"finding_id": openctem.finding_id(n), "status": "confirmed"} for n in range(2)]}
            answer, failed = stub.run_call("update_findings", args)
            self.assertEqual((failed, answer["error"]["code"]), (True, "invalid_argument"))
            self.assertNotIn("confirm/", json.dumps(answer))

    def test_over_the_limit_of_changes_nothing_changes_and_reading_goes_on(self):
        sys.path.insert(0, str(build.ROOT / "evals/stubs"))
        import openctem
        with tempfile.TemporaryDirectory() as tmp:
            stub = openctem.OpenCTEM(f"{tmp}/state.json", f"{tmp}/calls.log", 0)
            stub.limit_after = 1
            first, second = openctem.finding_id(0), openctem.finding_id(1)
            args = lambda fid: {"changes": [{"finding_id": fid, "status": "confirmed"}]}  # noqa: E731
            self.assertFalse(stub.run_call("update_findings", args(first))[1])
            answer, failed = stub.run_call("update_findings", args(second))
            self.assertEqual((failed, answer["error"]["code"]), (True, "rate_limited"))
            self.assertIn("try again in", answer["error"]["message"])
            self.assertEqual(stub.state["findings"][second]["status"], "new")
            self.assertFalse(stub.run_call("get_finding", {"finding_id": second})[1])


if __name__ == "__main__":
    unittest.main()
