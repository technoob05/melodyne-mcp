import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import server


def req(i, method, params=None):
    out = {"jsonrpc": "2.0", "id": i, "method": method}
    if params is not None:
        out["params"] = params
    return out


class ProtocolTests(unittest.TestCase):
    def test_stdio_survives_bad_requests(self):
        messages = [
            "{not-json",
            json.dumps(["not a request"]),
            json.dumps({"jsonrpc": "2.0", "id": 1}),
            json.dumps(req(2, "initialize", ["not an object"])),
            json.dumps(req(3, "unknown")),
            json.dumps(req(4, "tools/call", {"name": "unknown"})),
            json.dumps(req(5, "tools/call", {"name": "status", "arguments": []})),
            '{"jsonrpc":"2.0","id":6,"method":"ping","params":{"x":NaN}}',
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "status"}}),
            json.dumps(req(7, "ping")),
            json.dumps(req(8, "initialize")),
            json.dumps(req(9, "tools/list")),
        ]
        proc = subprocess.run([sys.executable, str(Path(server.__file__))],
                              input="\n".join(messages) + "\n", capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        responses = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([(r["id"], r["error"]["code"]) for r in responses[:8]],
                         [(None, -32700), (None, -32600), (None, -32600), (2, -32602),
                          (3, -32601), (4, -32602), (5, -32602), (None, -32700)])
        self.assertEqual([r["id"] for r in responses[8:]], [7, 8, 9])
        self.assertEqual(responses[8]["result"], {})
        self.assertIn("protocolVersion", responses[9]["result"])
        self.assertIn("tools", responses[10]["result"])

    def test_invalid_tool_args_never_invoke_mock(self):
        mock = Mock(return_value="safe mock")
        with patch.dict(server.TOOLS, {"fake": (mock, "mock only", {"x": {"type": "number"}})}):
            for args in ({}, {"x": True}, {"x": float("nan")}, {"x": "3"}, {"x": 3, "extra": 1}, [], None):
                result = server.handle_message(req(1, "tools/call", {"name": "fake", "arguments": args}))
                self.assertEqual(result["error"]["code"], -32602)
            mock.assert_not_called()
            ok = server.handle_message(req(2, "tools/call", {"name": "fake", "arguments": {"x": 3}}))
            mock.assert_called_once_with(x=3)
            self.assertEqual(ok["result"]["content"], [{"type": "text", "text": "safe mock"}])
            mock.side_effect = RuntimeError("mock failure")
            result = server.handle_message(req(3, "tools/call", {"name": "fake", "arguments": {"x": 4}}))
            self.assertTrue(result["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
