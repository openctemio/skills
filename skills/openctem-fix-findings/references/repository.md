# Reading the repository

Code and leaked secrets are judged in the repository. While you check findings you only read: no commit, no push, no change in the repository. A sign-in made for reading is not a yes to anything else.

## Where it is

- Look only in the folder the person works in, or names. Never search the disk for it.
- Never open a credential file or a keychain, and never read environment variables, to find a sign-in. Git uses the sign-in by itself, or there is none.
- Check that it is the right repository before you use it.
- Read the commit of the finding with `git cat-file blob <commit>:<path>`. It checks nothing out.

## Ask Git, without a prompt

`GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never git ls-remote <address>`

For an SSH address, also set GIT_SSH_COMMAND to `ssh -o BatchMode=yes`.

The address in a finding came from a scan report. Run this only for a host the person named or already uses in this work, with an https or SSH address. An address, commit or path with anything but letters, digits and `. _ - / : @` is not put into a command.

## A repository that is not on the machine, or a commit that is missing

Fetch only when the person said yes for that host, once in this conversation. Fetch into a new empty folder outside their work, so that nothing is checked out and nothing from the repository runs:

1. `git init --bare <folder>`
2. `git -C <folder> -c core.hooksPath=/dev/null fetch --depth 1 --no-tags --no-recurse-submodules <address> <commit>`
3. Read with `git -C <folder> cat-file blob <commit>:<path>`, and search with `git -C <folder> grep <word> <commit>`.

No checkout, no submodules, no build, no script of the repository. Leave out `--depth 1` only when older commits matter. Delete the folder at the end.

## When Git refuses

`could not read Username` or `Permission denied` means there is no sign-in. `Authentication failed`: it is wrong or expired. `not found`: no right to it, or a wrong address. `Could not resolve host` or a timeout is the network, not the sign-in.

Say it once for each host, in plain words, with the steps below. Then go on with the findings that do not need the repository, and try again at the end.

The person does this in their own terminal, never in this conversation. A token or password is never pasted here, and never put into the address.

| Host | Sign in with the browser |
|---|---|
| GitHub | `gh auth login`, then `gh auth setup-git` |
| GitLab, also their own | `glab auth login --hostname <host> --web --setup-git-credential-helper`, on a server without a browser `--device` instead of `--web` |
| Azure DevOps, Bitbucket | Git Credential Manager: run `git ls-remote <address>` and sign in in the window |

A browser sign-in usually gives their full rights, writing included, until they sign out. On a shared machine or a server, or for a long run, a read-only token that ends soon is better.

All steps, and how to end the access afterwards: https://docs.openctem.io/user-guide/let-your-ai-app-read-code/

An application that cannot run Git uses its own connector for the Git provider, when the organization allows it, or works from the lines OpenCTEM sends.
