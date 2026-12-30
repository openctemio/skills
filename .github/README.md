# OpenCTEM skills

Short instructions that show an AI application how to finish the daily work with security findings, in OpenCTEM, in a Jira project, or in both: check every finding until none is left, fix them, look into a system, write the report. Plain text in the open [Agent Skills](https://agentskills.io/specification) format, without scripts.

[What each skill does, what it may change, and how to connect](../README.md)

## Install from this repository

These commands add the skills. The connection to your OpenCTEM or Jira is a second step, for each application under [Install](../README.md#install).

| Application | Add | Update | Remove |
|---|---|---|---|
| Claude Code | `claude plugin marketplace add openctemio/skills`<br>`claude plugin install openctem@openctem` | `claude plugin marketplace update openctem`<br>`claude plugin update openctem@openctem` | `claude plugin uninstall openctem@openctem`<br>`claude plugin marketplace remove openctem` |
| Claude on the web and desktop | Plugins, Add, Add marketplace, enter `openctemio/skills`, then add `openctem` | Automatic, or Check for updates | Plugins, Add, Manage marketplaces, Remove |
| Codex | `codex plugin marketplace add openctemio/skills`<br>`codex plugin add openctem@openctem` | `codex plugin marketplace upgrade openctem`<br>`codex plugin add openctem@openctem` | `codex plugin remove openctem@openctem`<br>`codex plugin marketplace remove openctem` |
| Copilot CLI | `copilot plugin marketplace add openctemio/skills`<br>`copilot plugin install openctem@openctem` | `copilot plugin update openctem` | `copilot plugin uninstall openctem`<br>`copilot plugin marketplace remove openctem` |
| VS Code | "Chat: Install Plugin from Source" in the command palette, enter `https://github.com/openctemio/skills` | "Chat: Update Plugins" | Agent Customizations, Plugins, Uninstall |
| Gemini CLI | `gemini extensions install https://github.com/openctemio/skills` | `gemini extensions update openctem` | `gemini extensions uninstall openctem` |
| Kiro editor | Agent Steering & Skills, +, Import a skill, from a repository URL, once for each skill: `https://github.com/openctemio/skills/tree/main/skills/openctem-verify-findings` | Import it again | Delete its folder in `~/.kiro/skills` |
| Cursor, OpenCode, goose, Kiro CLI and others that read `~/.agents/skills` | `git clone https://github.com/openctemio/skills openctem-skills`, then [copy the skills](../README.md#copy-the-skills) | `git -C openctem-skills pull`, then copy again | See the same section |

These steps follow the documentation of each application on 30 December 2026. We ran the commands for Claude Code with a git copy of this repository, and those for Codex, Copilot CLI and Gemini CLI from a folder on the computer. The others were not tried.

To stay on one version until you have read what changed, name it: `openctemio/skills#v2.0.0` for Claude Code and Copilot CLI, `--ref v2.0.0` for Codex and Gemini CLI. The versions are in the [changelog](../CHANGELOG.md).

OpenCTEM has the skills built in, always in the version that fits its tools: applications read them there with the tool `get_guide`, without any installation, and the page Settings, Outside AI apps (MCP) offers them as a file.

## Take part

[How to change a skill](../CONTRIBUTING.md), [how they are tried](../evals/README.md), [security](../SECURITY.md). License: [Apache 2.0](../LICENSE).
