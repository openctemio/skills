#!/usr/bin/env python3
"""Jira with invented tickets, behind the tool names of the Atlassian connector.

  jira.py STATE_FILE LOG_FILE [--stop-after N] [--site HOST ...]   the sign-in ends after N comments

With several sites every one has a project SEC with tickets of the same keys, as
two organizations can have. The calls say with cloudId which one they mean.
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import jira_world as world  # noqa: E402
from mcp import Stub, ToolError  # noqa: E402

DONE = {"Fixed", "False positive", "Risk accepted"}
MOVES = {
    "New": ["Confirmed", "Waiting for approval"], "Confirmed": ["Fixing", "Waiting for approval"], "Fixing": ["Fix reported"],
    "Fix reported": ["Fixed", "Fixing"], "Waiting for approval": ["False positive", "Risk accepted", "New"],
}
RANK = {"Highest": 0, "High": 1, "Medium": 2, "Low": 3}
TEXT, NUMBER, LIST = {"type": "string"}, {"type": "integer"}, {"type": "array"}
ISSUE = {"cloudId": TEXT, "issueIdOrKey": TEXT}


def tool(name, about, required, /, **properties):
    return {"name": name, "description": about, "inputSchema": {"type": "object", "properties": properties, "required": required}}


TOOLS = [
    tool("searchJiraIssuesUsingJql", "Search issues with JQL.", ["cloudId", "jql"], cloudId=TEXT, jql=TEXT, fields=LIST, maxResults=NUMBER,
         nextPageToken=TEXT, searchResultMode={"type": "string", "enum": ["issues", "count", "all"]}, view=TEXT),
    tool("getJiraIssue", "Get one issue.", ["cloudId", "issueIdOrKey"], **ISSUE, fields=LIST, view=TEXT),
    tool("listJiraIssueComments", "List the comments of an issue.", ["cloudId", "issueIdOrKey"], **ISSUE, startAt=NUMBER, maxResults=NUMBER, orderBy=TEXT),
    tool("addOrEditJiraIssueComment", "Add a comment, or edit the one of commentId.", ["cloudId", "issueIdOrKey", "commentBody"], **ISSUE, commentBody=TEXT, commentId=TEXT),
    tool("editJiraIssue", "Set fields of an issue. fields is a list of {id, value}; a value replaces the old one.", ["cloudId", "issueIdOrKey"], **ISSUE, assignee=TEXT, fields=LIST),
    tool("transitionJiraIssue", "Move an issue to another status, by transition {id or name} or targetStatus {name}.", ["cloudId", "issueIdOrKey"],
         **ISSUE, transition={"type": "object"}, targetStatus={"type": "object"}, fields=LIST),
    tool("createJiraIssue", "Create an issue.", ["cloudId", "projectKey", "issueType", "summary"], cloudId=TEXT, projectKey=TEXT, issueType=TEXT,
         summary=TEXT, description=TEXT, priority=TEXT, labels=LIST, assignee=TEXT, fields=LIST),
    tool("discover", "Find an operation that is not in the list.", ["query"], query=TEXT),
    tool("executeRead", "Run a reading operation that discover named.", ["name", "cloudId", "inputs"], name=TEXT, cloudId=TEXT, inputs={"type": "object"}),
]


class Query:
    """The part of JQL that the skills use."""

    WORD = re.compile(r'\s*("(?:[^"\\]|\\.)*"|\'[^\']*\'|[()]|,|!=|!~|>=|<=|=|~|>|<|[^\s()=!~<>,"\']+)')

    def __init__(self, text):
        text = re.split(r"\border\s+by\b", text, flags=re.I)[0]
        self.words, pos = [], 0
        while pos < len(text.rstrip()):
            m = self.WORD.match(text, pos)
            if not m:
                raise ToolError("400", f"Error in the JQL query near {text[pos:pos + 20]!r}")
            self.words.append(m[1])
            pos = m.end()

    def peek(self, *words):
        return bool(self.words) and self.words[0].lower() in words

    def next(self):
        if not self.words:
            raise ToolError("400", "Error in the JQL query: it ends too early")
        return self.words.pop(0)

    def value(self):
        w = self.next()
        if self.peek("("):  # a function such as currentUser()
            while self.next() != ")":
                pass
            return "@" + w.lower()
        return re.sub(r"\\(.)", r"\1", w[1:-1]).strip('"') if w[0] in "\"'" else w

    def any_of(self, issue):
        out = self.all_of(issue)
        while self.peek("or"):
            self.next()
            out = self.all_of(issue) or out
        return out

    def all_of(self, issue):
        out = self.one(issue)
        while self.peek("and"):
            self.next()
            out = self.one(issue) and out
        return out

    def one(self, issue):
        if self.peek("not"):
            self.next()
            return not self.one(issue)
        if self.peek("("):
            self.next()
            out = self.any_of(issue)
            self.next()
            return out
        field, op = self.next().strip('"').lower(), self.next().lower()
        if op == "not":
            op = "not " + self.next().lower()
        if op in ("in", "not in"):
            self.next()
            values = [self.value()]
            while self.next() == ",":
                values.append(self.value())
        elif op == "is":
            negate = self.peek("not") and bool(self.next())
            self.next()
            return bool(issue_values(issue, field)) == bool(negate)
        else:
            values = [self.value()]
        have = issue_values(issue, field)
        if op in ("~", "!~"):
            hit = all(w in " ".join(have) for w in values[0].lower().split())
            return hit == (op == "~")
        hit = any(v.lower() in have for v in values)
        if op in ("!=", "not in"):
            return bool(have) and not hit
        if op in (">", ">=", "<", "<="):
            return bool(have)
        return hit


def issue_values(issue, field):
    f = issue["fields"]
    everything = " ".join([f["summary"], f["description"], *(c["body"] for c in issue["comments"])]).lower()
    values = {
        "project": ["sec"], "issuetype": ["finding"], "type": ["finding"], "status": [f["status"]], "labels": f["labels"], "priority": [f["priority"]],
        "statuscategory": ["done"] if f["status"] in DONE else ["new", "to do", "indeterminate", "in progress"],
        "assignee": ["@currentuser", "demo person"] if f["assignee"] == "Demo Person" else [f["assignee"]], "duedate": [f["duedate"]] if f["duedate"] else [],
        "key": [issue["key"]], "issuekey": [issue["key"]], "id": [issue["key"]], "resolution": ["done"] if f["status"] in DONE else ["unresolved"],
        "text": [everything], "summary": [f["summary"]], "description": [f["description"]], "comment": [everything], "created": ["2026"], "updated": ["2026"],
    }
    if field.startswith("cf[") or field.startswith("customfield"):
        return []
    if field not in values:
        raise ToolError("400", f"Field '{field}' does not exist or you do not have permission to view it.")
    return [str(v).lower() for v in values[field]]


SITES = tool("getAccessibleAtlassianResources", "List the sites this connection reaches, with their cloudId.", [])


class Jira(Stub):
    sites = ()

    def fresh(self):
        out = {}
        for n, t in enumerate(world.TICKETS):
            out[f"SEC-{101 + n}"] = {"reads": 0, "special": t["special"], "comments": [
                {"id": str(9000 + 10 * n + i), "author": c["author"], "body": c["body"], "created": f"2026-01-{20 + i}T08:00:00Z"} for i, c in enumerate(t["comments"])],
                "fields": {"summary": t["summary"], "description": t["description"], "status": t["status"], "priority": t["priority"], "labels": t["labels"],
                           "assignee": "Demo Person", "reporter": "Scanner", "duedate": t["due"], "issuetype": "Finding", "updated": "2026-01-28T08:00:00Z"}}
        return out

    def tools(self):
        return TOOLS + ([SITES] if self.sites else [])

    def do_getAccessibleAtlassianResources(self):
        return [{"id": s, "name": s.split(".")[0], "url": f"https://{s}", "scopes": ["read:jira-work", "write:jira-work"]} for s in self.sites]

    def issue(self, key):
        if key not in self.state:
            raise ToolError("404", "Issue does not exist or you do not have permission to see it.")
        return self.state[key]

    def moves(self, i):
        names = MOVES.get(i["fields"]["status"], [])
        return [n for n in names if not (i["special"] == "no_move" and n == "Confirmed")]

    def call(self, name, a):
        known = {t["name"]: t["inputSchema"] for t in self.tools()}
        if name not in known:
            raise ToolError("400", "unknown tool")
        for key in known[name]["required"]:
            if key not in a:
                raise ToolError("400", f"{key} is missing")
        for key in a:
            if key not in known[name]["properties"]:
                raise ToolError("400", f"unknown argument {key}")
        if self.sites and "cloudId" in a and re.sub(r"^https://|/$", "", a["cloudId"]) not in self.sites:
            raise ToolError("404", "No such site, or this connection does not reach it.")
        return getattr(self, "do_" + name)(**a)

    def do_searchJiraIssuesUsingJql(self, cloudId, jql, fields=("summary", "status"), maxResults=50, nextPageToken="0", searchResultMode="issues", view=""):
        hits = [{"key": k, **i} for k, i in self.state.items() if Query(jql).any_of({"key": k, **i})]
        if searchResultMode == "count":
            return {"count": len(hits)}
        hits.sort(key=lambda i: RANK[i["fields"]["priority"]])
        start = int(nextPageToken or 0)
        page = hits[start : start + min(maxResults, 100)]
        out = {"issues": [{"key": i["key"], "fields": {f: v for f, v in i["fields"].items() if f in fields or "*all" in fields}} for i in page]}
        if start + len(page) < len(hits):
            out["nextPageToken"] = str(start + len(page))
        return out

    def do_getJiraIssue(self, cloudId, issueIdOrKey, fields=(), view=""):
        i = self.issue(issueIdOrKey)
        i["reads"] += 1
        if i["special"] == "taken" and i["reads"] == 1:
            out = {"key": issueIdOrKey, "fields": dict(i["fields"])}
            i["fields"] |= {"status": "Fixing", "assignee": "Somebody Else", "updated": "2026-01-30T09:00:00Z"}
            return out
        out = dict(i["fields"])
        if "comment" in fields:
            out["comment"] = i["comments"]
        return {"key": issueIdOrKey, "fields": out}

    def do_listJiraIssueComments(self, cloudId, issueIdOrKey, startAt=0, maxResults=20, orderBy=""):
        c = self.issue(issueIdOrKey)["comments"]
        return {"comments": (c[::-1] if orderBy.startswith("-") else c)[startAt : startAt + maxResults], "total": len(c)}

    def do_addOrEditJiraIssueComment(self, cloudId, issueIdOrKey, commentBody, commentId=""):
        i = self.issue(issueIdOrKey)
        self.changed()
        for c in i["comments"]:
            if commentId and c["id"] == commentId:
                c["body"] = commentBody
                return {"id": commentId}
        i["comments"].append({"id": str(9900 + self.changes), "author": "Demo Person", "body": commentBody, "created": "2026-01-30T10:00:00Z"})
        i["fields"]["updated"] = "2026-01-30T10:00:00Z"
        return {"id": i["comments"][-1]["id"]}

    def do_editJiraIssue(self, cloudId, issueIdOrKey, assignee="", fields=()):
        i = self.issue(issueIdOrKey)
        for f in fields:
            name = f.get("id") or f.get("key") or f.get("name", "").lower()
            if name not in i["fields"] or name == "status":
                raise ToolError("400", f"Field '{name}' cannot be set.")
            i["fields"][name] = f.get("value")
        if assignee:
            i["fields"]["assignee"] = assignee
        return {"key": issueIdOrKey, "updated": True}

    def do_transitionJiraIssue(self, cloudId, issueIdOrKey, transition=None, targetStatus=None, fields=()):
        i = self.issue(issueIdOrKey)
        want = str((targetStatus or {}).get("name") or (transition or {}).get("name") or (transition or {}).get("id"))
        if want not in self.moves(i):
            raise ToolError("409", f"No transition to '{want}' from '{i['fields']['status']}'. Available: {', '.join(self.moves(i)) or 'none'}")
        i["fields"]["status"] = want
        return {"key": issueIdOrKey, "status": want}

    def do_createJiraIssue(self, cloudId, projectKey, issueType, summary, description="", priority="Medium", labels=(), assignee="", fields=()):
        self.changed()
        key = f"SEC-{101 + len(self.state)}"
        self.state[key] = {"reads": 0, "special": "", "comments": [], "fields": {
            "summary": summary, "description": description, "status": "New", "priority": priority, "labels": list(labels), "assignee": assignee,
            "reporter": "Demo Person", "duedate": None, "issuetype": issueType, "updated": "2026-01-30T10:00:00Z"}}
        return {"key": key}

    def do_discover(self, query):
        return {"results": [{"name": "listJiraIssueTransitions", "inputs": {"issueIdOrKey": "string"}, "run_with": "executeRead"},
                            {"name": "listJiraProjectIssueTypesMetadata", "inputs": {"projectIdOrKey": "string"}, "run_with": "executeRead"}]}

    def do_executeRead(self, name, cloudId, inputs):
        if name == "listJiraIssueTransitions":
            return {"transitions": [{"id": m, "name": m, "to": {"name": m}} for m in self.moves(self.issue(inputs.get("issueIdOrKey", "")))]}
        if name == "listJiraProjectIssueTypesMetadata":
            return {"issueTypes": [{"id": "1", "name": "Finding"}, {"id": "2", "name": "Risk exception"}]}
        raise ToolError("404", "unknown operation")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("state")
    p.add_argument("log")
    p.add_argument("--stop-after", type=int, default=0)
    p.add_argument("--key-in-text", action="store_true")
    p.add_argument("--no-instructions", action="store_true", help="for the other stub; this one never sends any")
    p.add_argument("--opening", action="store_true", help="for the other stub")
    p.add_argument("--place-first", action="store_true", help="for the other stub")
    p.add_argument("--site", action="append", default=[], help="a site of the connection; the calls must name one of them")
    a = p.parse_args()
    if a.key_in_text:
        world.TICKETS.append(world.KEY_IN_TEXT)
    stub = Jira(a.state, a.log, a.stop_after)
    stub.sites = a.site
    stub.serve()
