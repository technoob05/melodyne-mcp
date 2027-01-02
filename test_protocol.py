import contextlib
import io
import itertools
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

    def test_ambiguous_or_excessively_nested_json_cannot_stop_stdio(self):
        # Synthetic ping requests only. Duplicate keys at either level are
        # ambiguous, and a too-deep value exceeds the decoder recursion limit.
        lines = [
            '{"jsonrpc":"2.0","id":1,"method":"ping","method":"ping"}',
            '{"jsonrpc":"2.0","id":2,"method":"ping","params":{"x":1,"x":2}}',
            "[" * 10000 + "0" + "]" * 10000,
            json.dumps(req(3, "ping")),
        ]
        proc = subprocess.run([sys.executable, str(Path(server.__file__))],
                              input="\n".join(lines) + "\n", capture_output=True,
                              text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        responses = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(len(responses), 4)
        for response in responses[:2]:
            self.assertIsNone(response["id"])
            self.assertEqual(response["error"]["code"], -32700)
        # Runtime-specific JSON depth limits may allow the array to decode;
        # it is still not a valid request, and the next line must be served.
        self.assertIsNone(responses[2]["id"])
        self.assertIn(responses[2]["error"]["code"], (-32700, -32600))
        self.assertEqual(responses[3], {"jsonrpc": "2.0", "id": 3, "result": {}})

    def test_finite_routing_model_matches_stdio_and_mock_dispatch(self):
        # The six flags correspond to the finite Lean routing model. All 64
        # combinations enter main() through synthetic stdin, with a fake tool.
        fake = Mock(return_value="safe mock")
        with patch.dict(server.TOOLS, {"fake": (fake, "mock only", {"x": {"type": "number"}})}):
            for parsed, envelope, has_id, known, params, valid in itertools.product((False, True), repeat=6):
                with self.subTest(parsed=parsed, envelope=envelope, has_id=has_id,
                                  known=known, params=params, valid=valid):
                    message = {"jsonrpc": "2.0" if envelope else "1.0",
                               "method": "tools/call" if known else "missing",
                               "params": {"name": "fake", "arguments": {"x": 3 if valid else True}}
                                         if params else []}
                    if has_id:
                        message["id"] = 7
                    raw = json.dumps(message) if parsed else "{not-json"
                    # Independent priority table for expected routing.
                    if not parsed:
                        code = -32700
                    elif not envelope:
                        code = -32600
                    elif not has_id:
                        code = "silent"
                    elif not known:
                        code = -32601
                    elif not params or not valid:
                        code = -32602
                    else:
                        code = "dispatch"
                    fake.reset_mock()
                    out = io.StringIO()
                    with patch.object(sys, "stdin", io.StringIO(raw + "\n")), contextlib.redirect_stdout(out):
                        server.main()
                    self.assertEqual(fake.call_count, int(code == "dispatch"))
                    if code == "silent":
                        self.assertEqual(out.getvalue(), "")
                    elif code == "dispatch":
                        self.assertEqual(json.loads(out.getvalue())["result"]["content"],
                                         [{"type": "text", "text": "safe mock"}])
                    else:
                        self.assertEqual(json.loads(out.getvalue())["error"]["code"], code)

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
