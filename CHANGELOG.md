# Changelog

## 2.8.0

The application reads the source code with what it has, and helps the person when it has nothing.

- Before the first finding that needs code, the application looks once for the whole set what can read each repository. A connector for GitHub, GitLab, Bitbucket or Azure DevOps, a repository attached to the conversation or an open folder is used at once, without asking.
- When nothing reads a repository, the person gets the complete steps in the conversation, for their application and their Git host, one time. After "done" the application tries it itself and takes up the findings it put aside. "Skip" is an answer too.
- A text for the administrator, where only an administrator may add a connector.
- The code counts only when it is the same repository, at the commit of the finding or with the recorded line. Other code never supports "false positive".
- The place of a leaked secret is never opened, with any tool. To fix it, the file is opened only after the person said that the secret is revoked or changed.
- The skill for connecting has a row for source code that cannot be read.
- What is stored is written in the language of the organization; the two fixed marks stay English.
- Where a connection asks before changes, the application gives one link, says once where the asking is switched off, and waits. Before, it could hand out up to ten links.
- Shorter commands in Claude Code: `/openctem:verify-findings` in place of `/openctem:openctem-verify-findings`, and the same for the others. The old commands are gone after the update. Nothing changes in other applications.

## 2.7.0

The same facts give the same result.

- A finding with a CVE that was found by its version is decided by one list in one file, and the first line that is true gives the result. Before, two texts gave two answers.
- Not seen lately, or a repair that only could have happened, never changes a result. The next step is then a new check.
- "Not enough data" needs one named fact that is missing. A version inside the range next to the name of a Linux distribution is this, until the full package version is known.
- Every finding is opened before it gets a result. A list or the answer about a CVE does not show what was seen on the asset.
- One CVE in a package file and in the image built from it is one problem: the second finding is a duplicate.
- The first line of a comment also says how the result is known, for example "real, by version only" or "real, shown in a response".
- Checked again, the work begins with the earlier result. Another result needs new evidence, and the comment names it.
- New trials with the same findings in several runs count how often two runs give the same word.

## 2.6.0

Examples that the tools take, and one meaning of "urgent".

- Setting many findings to confirmed or in progress is one call with `changes`, each finding with its own status and reason. The examples showed the older form, one call for each finding. Checking and fixing findings need OpenCTEM 0.38.5 or later for it.
- The list of tools in `contracts/` is that of OpenCTEM 0.38.6, and a test runs every example in the guides against it.
- Most urgent means priority P0 or known to be exploited, whatever the severity. No guide searches for critical findings alone any more.
- A finding that scans have not seen lately is as urgent as before: it needs a retest.
- Asked for a file, the answer is the link to the page with the same filter, which has the export.

## 2.5.1

The steps to connect an application say what happens now.

- OpenCode: its sign-in needs a client id that an administrator registers once. The old command ended with "does not support dynamic client registration".
- Codex and Copilot CLI: you choose on the sign-in page how much the application may do. The steps said "for reading only".

## 2.5.0

Checking findings goes on to the next step.

- A table says what follows each result, and whether it is done at once or only proposed. "Check everything" does not give work to people, and nothing on the list of what is never done depends on a right or a setting.
- A leaked key or an exploited finding is named as soon as it is found.
- The job ends with exactly one offer, the most urgent that applies, as one question that a "yes" answers. When nothing is left, it says so.
- Checking findings: one rule, the same in both texts, for what was checked earlier. A result of any AI application counts, until a person changes the status, reopens the finding or comments. A finding that a scan has only seen again is not checked twice, and a comment that a person typed in the same words does not count.

## 2.4.1

- Signing in to GitLab: an old `glab` that does not know `--web` is named, with the version that is needed.

## 2.4.0

Checking and fixing findings say how to get at the code safely.

- The repository is looked for only in the folder the person works in or names. No search of the disk, and no look into stored sign-ins.
- Git is asked without a prompt, and only on a host the person uses. A missing repository is fetched only when the server or the person confirmed it and said yes for the host, at the start of a run, with nothing checked out and nothing run.
- A refused sign-in is said once for each host, with the steps: browser sign-in first, a read-only token for a shared machine or a long run.
- While findings are checked, the repository is only read.
- A hidden secret value is not looked for in other findings, in the repository or in its history. A finding with no description is scanned again.
- Every skill: files that hold sign-ins are never opened and the disk is never searched for them.

## 2.3.0

A long list of findings is worked through to the end.

- No limit on the size of the set. Batch after batch, with a one-line note of progress, and no question in between.
- Findings with one cause are investigated together. Each still needs evidence that holds for it.
- A limit of the server is a pause: judge the next findings, wait, go on. An application that cannot wait says how to continue.
- A part that cannot be judged no longer stops the rest, and a large group gets no repeated comments.

## 2.2.0

Changes are made at once, as OpenCTEM now does by default.

- A change you ask for is made without a second question. The answer of the server says what happened: done, waiting, refused.
- Checking findings records each result at once, real ones as confirmed. "Verify all" is the yes for the whole set.
- Fixing starts the work on each finding when it begins.
- A server or a person that wants to be asked works as before.
- Install by the name of the repository, and a quick start in the README.

## 2.1.0

- Every skill now begins with where it works: it names the organization, asks which one before a change when several are connected, and stops when the organization is not the expected one.
- After a change it says what the server said: done, waiting for a confirmation, requested, refused or partly done. An empty answer comes with its reason.
- Jira: one settings file for each organization. The new field `openctem_organization` ties it to the organization in OpenCTEM. Files without it stay valid. The site of the file goes into every call.
- `openctem-fix-findings` and `openctem-verify-findings` also start before a single small change.

## 2.0.0

- The skills now finish work instead of answering one question. New: `openctem-verify-findings`, `openctem-fix-findings`, `openctem-check-assets`, `openctem-write-findings`, `openctem-weekly-report` and `openctem-setup`.
- All skills also work with Jira alone, through the Atlassian connector, or with OpenCTEM and Jira together. One settings file for each organization says how its Jira project is built.
- `openctem-check-cve` asks `get_vulnerability`, which also knows installed components, and needs OpenCTEM 0.38.2.
- `openctem-my-work-today` starts with `my_work`, and says who has to act.
- A pasted key, password or token is never repeated or used. The person is told to delete it and to sign in instead.

## 1.0.0

- First version, inside OpenCTEM: `openctem-my-work-today` and `openctem-check-cve`.
