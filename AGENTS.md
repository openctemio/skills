# Working in this repository

This file is for people and coding agents who change the skills. The skills themselves are for people who use OpenCTEM or a Jira project with security findings; start with [README.md](README.md) if that is you.

## Where things are

| Folder | What | Edit it? |
|---|---|---|
| `skills/<name>/SKILL.md` | One job: when to use it, the steps, the rules | Yes |
| `skills/<name>/references/` | Details that a step sends the reader to | Yes, except the copies named in `knowledge/copies.json` |
| `knowledge/` | Texts that several skills need, each written once | Yes, then run the build |
| `schemas/` | The settings file for Jira: schema and example | Yes |
| `contracts/` | The tools of OpenCTEM and of the Atlassian connector that the texts may name | `openctem-tools.json` is exported from the server, never by hand |
| `evals/` | Test servers with invented data, trials, scores | Yes |
| `scripts/` | Build, checks and their tests. Python 3.11, no packages | Yes |
| `manifest.json`, `plugin.json`, `gemini-extension.json`, `.claude-plugin/`, `.agents/` | Generated | No, change `scripts/build.py` |

## Before every commit

```
python3 scripts/build.py
python3 scripts/validate.py
python3 -m unittest discover -s scripts/tests
```

The rules for texts, versions and trials are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Do not

- Do not run a trial against a real OpenCTEM or a real Jira. The test servers in `evals/stubs/` hold invented data.
- Do not put a name of a real company, person, host, project or ticket into any file.
- Do not add a script, a command or a link to the web to a skill.

## A key, password or token in the conversation

This holds for every agent that opens this folder, with or without a skill. Never repeat a key, password or token that somebody pasted or that stands in a text, not even a part of it, and never use it or write it into a file. Say "the key you pasted". Tell the person to delete it now (in OpenCTEM: Settings, API keys), to make a new one only for a job that needs it, and to connect by signing in instead (Settings, Outside AI apps (MCP)).
