import base64, json, math, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
MEL = HERE / "mel"
APP = os.environ.get("MELODYNE_APP", "/Applications/Melodyne 5/Melodyne.app")
DROP = pathlib.Path.home() / "Documents"
ALGORITHMS = ["Universal", "Percussive", "Percussive Pitched", "Melodic", "Polyphonic Sustain", "Polyphonic Decay"]


def mel(*a, ok=False):
    r = subprocess.run([str(MEL), *map(str, a)], capture_output=True, text=True, timeout=30)
    if r.returncode and not ok:
        raise RuntimeError((r.stdout + r.stderr).strip())
    return r.stdout.strip()


def until(f, seconds):
    end = time.time() + seconds
    while time.time() < end:
        v = f()
        if v:
            return v
        time.sleep(0.4)
    return None


def ticked():
    return next((l[2:].replace(" (off)", "") for l in mel("ticks", "Algorithm").splitlines() if l.startswith("✓")), None)


def windows():
    return [l.split() for l in mel("windows").splitlines()]


def open_audio(path):
    p = pathlib.Path(path).expanduser().resolve()
    if not p.is_file():
        raise RuntimeError(f"no such file: {p}")
    subprocess.run(["open", "-g", "-a", APP, str(p)], check=True)
    time.sleep(5)
    return f"opened {p.name} in the background"


def look():
    f = pathlib.Path(tempfile.mkdtemp()) / "w.png"
    subprocess.run(["screencapture", "-x", "-o", "-l" + mel("id"), str(f)], check=True)
    w = mel("windows").splitlines()[0].split()[2].split("x")[0]
    subprocess.run(["sips", "-Z", w, str(f)], check=True, capture_output=True)
    data = base64.b64encode(f.read_bytes()).decode()
    shutil.rmtree(f.parent)
    return data


def set_algorithm(name):
    if name not in ALGORITHMS:
        raise RuntimeError("choose one of: " + ", ".join(ALGORITHMS))
    x, y = (int(v) for v in windows()[0][2].split("x"))
    mel("click", x * 0.72, y - 33)
    mel("menu", "Edit", "Select All")
    time.sleep(0.4)
    mel("menu", "Algorithm", name)
    time.sleep(0.8)
    mel("press", "Redetect", ok=True)
    if not until(lambda: ticked() == name, 15):
        raise RuntimeError(f"the algorithm is {ticked()}, not {name}")
    return f"algorithm is {name}"


def export(dest):
    out = pathlib.Path(dest).expanduser().resolve()
    if out.exists():
        raise RuntimeError(f"{out} exists; nothing was written")
    before = set(DROP.glob("*.wav"))
    mel("menu", "File", "Export ...")
    w = until(lambda: next((r[0] for r in windows() if r[2] == "528x142"), None), 5)
    if not w:
        raise RuntimeError("the export window did not open")
    mel("click", 470, 125, f"win={w}")
    if not until(lambda: "'Choose Export Directory'" in mel("tree"), 6):
        raise RuntimeError("the folder window did not open")
    for row in ("Desktop", "Documents"):
        mel("row", row)
        time.sleep(0.6)
    mel("press", "Open")
    f = until(lambda: next(iter(set(DROP.glob("*.wav")) - before), None), 20)
    if not f:
        raise RuntimeError("no file appeared")
    size = -1
    while size != f.stat().st_size:
        size = f.stat().st_size
        time.sleep(0.7)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(f, out)
    return f"wrote {out} ({size} bytes)"


def status():
    return "\n".join(["algorithm: " + str(ticked()), "windows:", mel("windows"), "controls:", mel("tree")[:1500]])


N, S = {"type": "number"}, {"type": "string"}
TOOLS = {
    "status": (status, "Open windows, the current algorithm and the buttons on show.", {}),
    "open_audio": (open_audio, "Open an audio file in Melodyne without bringing it to the front.", {"path": S}),
    "set_algorithm": (set_algorithm, "Select every note and detect again with this algorithm. Earlier edits in the clip are lost.", {"name": {"type": "string", "enum": ALGORITHMS}}),
    "look": (look, "Picture of the Melodyne window. One pixel is one unit for click and drag.", {}),
    "click": (lambda x, y: mel("click", x, y) or look(), "Click at window coordinates, then return a picture. A selected note shows its name and cents in the toolbar.", {"x": N, "y": N}),
    "drag": (lambda x, y, to_x, to_y: mel("drag", x, y, to_x, to_y) or look(), "Drag at window coordinates, then return a picture. Drag a note up or down to change its pitch; read the new name in the toolbar.", {"x": N, "y": N, "to_x": N, "to_y": N}),
    "undo": (lambda: mel("menu", "Edit", "Undo") and "undone", "Undo the last edit.", {}),
    "export": (export, "Export the open clip as WAV to this path. Never overwrites a file.", {"path": S}),
}


def call(name, args):
    if name == "export":
        args = {"dest": args["path"]}
    r = TOOLS[name][0](**args)
    if name in ("look", "click", "drag"):
        return [{"type": "image", "data": r, "mimeType": "image/png"}]
    return [{"type": "text", "text": str(r)}]


def reply(m):
    k, p = m["method"], m.get("params", {})
    if k == "initialize":
        return {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "melodyne", "version": "0.1.0"}}
    if k == "ping":
        return {}
    if k == "tools/list":
        return {"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": a, "required": list(a), "additionalProperties": False}} for n, (_, d, a) in TOOLS.items()]}
    if k == "tools/call":
        try:
            return {"content": call(p["name"], p.get("arguments", {}))}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def valid_arguments(name, args):
    if not isinstance(name, str) or name not in TOOLS or not isinstance(args, dict):
        return False
    properties = TOOLS[name][2]
    if args.keys() != properties.keys():
        return False
    for key, schema in properties.items():
        value = args[key]
        if schema["type"] == "string" and not isinstance(value, str):
            return False
        if schema["type"] == "number" and (type(value) not in (int, float)
                                             or (type(value) is float and not math.isfinite(value))):
            return False
        if "enum" in schema and value not in schema["enum"]:
            return False
    return True


def handle_message(m):
    if (not isinstance(m, dict) or m.get("jsonrpc") != "2.0"
            or not isinstance(m.get("method"), str) or not m["method"]
            or ("id" in m and m["id"] is not None and type(m["id"]) not in (str, int, float))
            or (type(m.get("id")) is float and not math.isfinite(m["id"]))):
        return error(None, -32600, "Invalid Request")
    # Notifications never receive a reply and never start a tool call.
    if "id" not in m:
        return None
    request_id, method = m["id"], m["method"]
    if method not in ("initialize", "ping", "tools/list", "tools/call"):
        return error(request_id, -32601, "Method not found")
    params = m.get("params", {})
    if not isinstance(params, dict):
        return error(request_id, -32602, "Invalid params")
    if method == "initialize" and not isinstance(params.get("protocolVersion", "2025-06-18"), str):
        return error(request_id, -32602, "Invalid params")
    if method == "tools/call" and not valid_arguments(params.get("name"), params.get("arguments", {})):
        return error(request_id, -32602, "Invalid tool name or arguments")
    return {"jsonrpc": "2.0", "id": request_id, "result": reply(m)}


def reject_constant(value):
    raise ValueError("non-JSON number")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line, parse_constant=reject_constant, parse_float=finite_float,
                                 object_pairs_hook=unique_object)
        except (ValueError, RecursionError):
            response = error(None, -32700, "Parse error")
        else:
            response = handle_message(message)
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
