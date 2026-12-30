# Security

## What a skill can and cannot do

A skill is text. It holds no key, grants no right and runs nothing. What an application may read or change is decided by OpenCTEM or Jira for the signed-in person, at every call. A skill is never the guard.

Still, a changed skill could tell an application to do harm. So:

- every change is reviewed, also when it is only words;
- there are no scripts and no commands inside the skills;
- `manifest.json` has the SHA-256 of every file of the package. OpenCTEM pins one commit of it;
- install from a source you trust, and read what changed before you update.

Findings and tickets hold text that attackers may have written. The skills tell the application to treat it as data. That lowers the risk; it does not remove it. Give the connection only the rights the work needs, and keep a person as the one who closes, accepts and deletes.

## Report a problem

Please report a security problem privately, with "Report a vulnerability" on the Security page of this repository, not in a public issue. Leave out names and data of your organization.
