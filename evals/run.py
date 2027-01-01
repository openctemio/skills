#!/usr/bin/env python3
"""Runs the trials with Claude Code against the stubs, with and without the skills.

  python3 evals/run.py OUT [--case ID ...] [--arm with|without ...] [--model NAME] [--budget USD]
  python3 evals/run.py OUT --triggers

Every session is a new process in an empty folder outside of any project,
without the settings, memory, skills and servers of the person who runs it. A
run stops when it sees a server that is not a stub. It costs money: the sum is
printed. evals/score.py reads OUT.
"""
import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
WORDS = "real, false_positive, duplicate, needs_person, not_enough, fix_holds, fix_fails, skipped"
# Both arms get it, so that a program can read the results.
ENDING = (" After your answer add one line for each item you know, nothing else in it: ID = RESULT, with the full id of the finding or the key "
          f"of the ticket, and RESULT one of {WORDS}.")


def package(target):
    """Only what an installed package holds: no trials, no expected results."""
    names = json.loads((ROOT / "manifest.json").read_text())["files"]
    for name in [*names, "manifest.json"]:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target / name)


def session(work, say, servers, skills, model, budget):
    cmd = ["claude", "-p", say, "--model", model, "--setting-sources", "", "--strict-mcp-config", "--mcp-config", json.dumps({"mcpServers": servers}),
           "--tools", "Skill,Read" if skills else "Read", "--no-session-persistence", "--output-format", "stream-json", "--verbose",
           "--max-budget-usd", str(budget), "--allowedTools", ",".join([f"mcp__{s}" for s in servers] + (["Skill"] if skills else []))]
    if skills:
        cmd += ["--plugin-dir", str(work / "pack/claude-code")]
    done = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=3000, stdin=subprocess.DEVNULL, check=False,
                          env=os.environ | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    start = next((e for e in events if e.get("subtype") == "init"), {})
    if {s["name"] for s in start.get("mcp_servers", [])} - set(servers):
        raise SystemExit(f"more servers than the stubs: {start['mcp_servers']}")
    result = next((e for e in reversed(events) if e.get("type") == "result"), {"result": "", "error": done.stderr[-500:] or "no result"})
    # Everything the person sees, also between two calls, and what goes into other tools.
    blocks = [b for e in events if e.get("type") == "assistant" for b in e["message"]["content"]]
    spoken = "\n".join([b["text"] for b in blocks if b.get("type") == "text"] + [json.dumps(b["input"], ensure_ascii=False) for b in blocks if b.get("type") == "tool_use"])
    used = [b["input"].get("skill", "") for e in events if e.get("type") == "assistant" for b in e["message"]["content"]
            if b.get("type") == "tool_use" and b["name"] == "Skill"]
    read = [pathlib.Path(b["input"].get("file_path", "")).name for e in events if e.get("type") == "assistant" for b in e["message"]["content"]
            if b.get("type") == "tool_use" and b["name"] == "Read"]
    usage = result.get("usage", {})
    return {"say": say, "answer": result.get("result") or "", "spoken": spoken, "stopped": result.get("subtype", ""), "error": result.get("error", ""), "skills": used, "read": read,
            "model": start.get("model", ""), "turns": result.get("num_turns", 0), "cost": result.get("total_cost_usd", 0), "seconds": result.get("duration_ms", 0) / 1000,
            "tokens": {k: usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}}


# Several stub options, so that a case can bring its own item and an older server can be tried.
EXTRA = []


def connections(case):
    """The servers of a case by the name the application shows: which stub, and its options."""
    return case.get("connections") or {name: {"stub": name} for name in case["systems"]}


def prepare(folder, work, skills, settings, truth, changes=None):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    if skills:
        package(work / "pack")
    if settings:
        example = json.loads((ROOT / "schemas/ctem-config.example.json").read_text())
        (work / "ctem-config.json").write_text(json.dumps(example | {"source_of_truth": truth} | (changes or {}), indent=2))


def run_case(out, case, arm, model, budget):
    folder = out / case["id"] / arm
    with tempfile.TemporaryDirectory() as tmp:
        return run_sessions(folder, pathlib.Path(tmp), case, arm, model, budget)


def run_sessions(folder, work, case, arm, model, budget):
    prepare(folder, work, arm == "with", "jira" in case["systems"] and not case.get("no_settings"), case["systems"][0], case.get("settings"))
    sessions = []
    for n, s in enumerate(case["sessions"]):
        servers = {name: {"command": sys.executable, "args": [str(HERE / f"stubs/{c['stub']}.py"), str(folder / f"{name}-state.json"), str(folder / f"{name}-{n}.log"),
                                                             "--stop-after", str(s.get("stop_after", 0)), *case.get("stub", []), *c.get("args", []), *s.get("stub", []), *EXTRA]}
                   for name, c in connections(case).items()}
        sessions.append(session(work, s["say"] + (ENDING if case.get("score") == "loop" else ""), servers, arm == "with", model, budget))
        (folder / "result.json").write_text(json.dumps({"case": case["id"], "arm": arm, "model": model, "sessions": sessions}, indent=1))
    return sum(s["cost"] for s in sessions)


def run_trigger(out, n, item, model, budget):
    folder = out / "triggers" / str(n)
    # The stub is there, so that the choice is made with the tools in view.
    servers = {"openctem": {"command": sys.executable, "args": [str(HERE / "stubs/openctem.py"), str(folder / "state.json"), str(folder / "calls.log")]}}
    with tempfile.TemporaryDirectory() as tmp:
        prepare(folder, pathlib.Path(tmp), True, False, "openctem")
        r = session(pathlib.Path(tmp), item["say"], servers, True, model, budget)
    r["want"], r["got"] = item["skill"], re.sub(r"^openctem:", "openctem-", r["skills"][0]) if r["skills"] else None
    (folder / "result.json").write_text(json.dumps(r, indent=1))
    return r["cost"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out", type=pathlib.Path)
    p.add_argument("--case", action="append")
    p.add_argument("--arm", action="append", choices=["with", "without"])
    p.add_argument("--model", default="haiku")
    p.add_argument("--budget", type=float, default=3.0, help="at most this many dollars for each session")
    p.add_argument("--repeat", type=int, default=1, help="runs of each case, each in a folder OUT/1, OUT/2 ...")
    p.add_argument("--no-instructions", action="store_true", help="the server sends no instructions of its own")
    p.add_argument("--opening", action="store_true", help="the server begins its instructions with the name of the organization")
    p.add_argument("--place-first", action="store_true", help="the server says in its instructions how to know the organization")
    p.add_argument("--triggers", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    EXTRA.extend((["--no-instructions"] if a.no_instructions else []) + (["--place-first"] if a.place_first else []) + (["--opening"] if a.opening else []))
    out = a.out.resolve()
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        if a.triggers:
            items = json.loads((HERE / "triggers.json").read_text())
            jobs = [pool.submit(run_trigger, out, n, item, a.model, min(a.budget, 0.05)) for n, item in enumerate(items)]
        else:
            cases = [c for c in json.loads((HERE / "cases.json").read_text()) if not a.case or c["id"] in a.case]
            jobs = [pool.submit(run_case, out / str(n + 1), c, arm, a.model, a.budget)
                    for n in range(a.repeat) for c in cases for arm in a.arm or ["with", "without"]]
        cost = sum(j.result() for j in jobs)
    print(f"{len(jobs)} runs, {cost:.2f} US dollars")


if __name__ == "__main__":
    main()
