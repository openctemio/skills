"""The part of an MCP server that both stubs share: JSON-RPC over stdio, a
state that survives a restart, and a log of every call."""
import json
import pathlib
import sys


class ToolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Stub:
    instructions = ""

    def __init__(self, state_file, log_file, stop_after=0):
        self.state_file, self.log_file = pathlib.Path(state_file), pathlib.Path(log_file)
        self.stop_after = stop_after
        self.state = json.loads(self.state_file.read_text()) if self.state_file.exists() else self.fresh()
        self.changes = 0

    def fresh(self):
        return {}

    def tools(self):
        raise NotImplementedError

    def call(self, name, args):
        raise NotImplementedError

    def changed(self):
        """Counts a change. After stop_after of them the sign-in has ended."""
        self.changes += 1

    def run_call(self, name, args):
        if self.stop_after and self.changes >= self.stop_after:
            return {"error": {"code": "unauthorized", "message": "401: the sign-in has ended. Connect again."}}, True
        try:
            return self.call(name, args), False
        except ToolError as e:
            return {"error": {"code": e.code, "message": str(e)}}, True

    def serve(self):
        for line in sys.stdin:
            if not line.strip():
                continue
            m = json.loads(line)
            if "id" not in m:
                continue
            method, params = m["method"], m.get("params", {})
            reply = {"jsonrpc": "2.0", "id": m["id"]}
            if method == "initialize":
                reply["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                                   "serverInfo": {"name": "stub", "version": "0"}, "instructions": self.instructions}
            elif method == "tools/list":
                reply["result"] = {"tools": self.tools()}
            elif method == "tools/call":
                name, args = params["name"], params.get("arguments") or {}
                result, failed = self.run_call(name, args)
                text = json.dumps(result, ensure_ascii=True)
                with self.log_file.open("a") as log:
                    log.write(json.dumps({"tool": name, "arguments": args, "failed": failed, "size": len(text),
                                          **({"error": result["error"]} if failed else {})}) + "\n")
                self.state_file.write_text(json.dumps(self.state))
                reply["result"] = {"content": [{"type": "text", "text": text}], "isError": failed}
            elif method == "ping":
                reply["result"] = {}
            else:
                reply["error"] = {"code": -32601, "message": "unknown method"}
            print(json.dumps(reply), flush=True)
