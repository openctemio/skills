# Changelog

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
