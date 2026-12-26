import base64, json, pathlib, subprocess, sys, tempfile

src, x, y, up, want = sys.argv[1], *map(float, sys.argv[2:5]), sys.argv[5]
p = subprocess.Popen([sys.executable, str(pathlib.Path(__file__).with_name("server.py"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
front = lambda: subprocess.run(["lsappinfo", "info", "-only", "name", subprocess.run(["lsappinfo", "front"], capture_output=True, text=True).stdout.strip()], capture_output=True, text=True).stdout.strip()


def ask(method, **params):
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}) + "\n")
    p.stdin.flush()
    return json.loads(p.stdout.readline())["result"]


def tool(name, a={}):
    r = ask("tools/call", name=name, arguments=a)
    c = r["content"][0]
    print(name, "ERROR" if r.get("isError") else "ok", c.get("text", "picture")[:90].replace("\n", " "), "| front:", front())
    return c


ask("initialize")
print([t["name"] for t in ask("tools/list")["tools"]])
tool("open_audio", {"path": src})
tool("set_algorithm", {"name": "Polyphonic Sustain"})
tool("drag", {"x": 947, "y": 484, "to_x": 947, "to_y": 419})
pic = tool("drag", {"x": x, "y": y, "to_x": x, "to_y": y - up})
pathlib.Path(want).with_suffix(".png").write_bytes(base64.b64decode(pic["data"]))
tool("export", {"path": want})
tool("export", {"path": want})
