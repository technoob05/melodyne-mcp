import Cocoa
import ApplicationServices
let a = Array(CommandLine.arguments.dropFirst())
func out(_ s: String) { print(s) }
func die(_ s: String) -> Never { print("error: " + s); exit(1) }
guard let app = NSWorkspace.shared.runningApplications.first(where: { ($0.executableURL?.lastPathComponent ?? "") == "Melodyne" }) else { die("Melodyne is not running") }
let pid = app.processIdentifier
let ax = AXUIElementCreateApplication(pid)
func get(_ e: AXUIElement, _ k: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, k as CFString, &v); return v }
func kids(_ e: AXUIElement) -> [AXUIElement] { (get(e, "AXChildren") as? [AXUIElement]) ?? [] }
func title(_ e: AXUIElement) -> String { (get(e, "AXTitle") as? String) ?? "" }
@_silgen_name("_AXUIElementCreateWithRemoteToken") func remoteElement(_ d: CFData) -> Unmanaged<AXUIElement>?
func axWindows() -> [AXUIElement] {
  let seen = kids(ax).filter { (get($0, "AXRole") as? String) == "AXWindow" }
  if !seen.isEmpty { return seen }
  var found: [AXUIElement] = []
  let end = Date().addingTimeInterval(3)
  for i in UInt64(0)..<6000 {
    if Date() > end { break }
    var d = Data()
    withUnsafeBytes(of: pid) { d.append(contentsOf: $0) }
    withUnsafeBytes(of: Int32(0)) { d.append(contentsOf: $0) }
    withUnsafeBytes(of: Int32(0x636f636f)) { d.append(contentsOf: $0) }
    withUnsafeBytes(of: i) { d.append(contentsOf: $0) }
    if let e = remoteElement(d as CFData)?.takeRetainedValue(), (get(e, "AXRole") as? String) == "AXWindow" { found.append(e) }
  }
  return found
}
struct W { let id: Int64; let x, y, w, h: Double }
func windows() -> [W] {
  let l = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
  return l.compactMap { d in
    guard (d["kCGWindowOwnerPID"] as? pid_t) == pid, ((d["kCGWindowLayer"] as? Int) ?? 0) < 20, let b = d["kCGWindowBounds"] as? [String: Double] else { return nil }
    let w = W(id: Int64(d["kCGWindowNumber"] as! Int), x: b["X"]!, y: b["Y"]!, w: b["Width"]!, h: b["Height"]!)
    return w.h > 100 && !(w.w == 500 && w.h == 500) ? w : nil }
}
func biggest() -> W { guard let w = windows().max(by: { $0.w * $0.h < $1.w * $1.h }) else { die("no window") }; return w }
let chosen = a.first(where: { $0.hasPrefix("win=") }).flatMap { Int64($0.dropFirst(4)) }
func mainWindow() -> W { if let c = chosen { guard let w = windows().first(where: { $0.id == c }) else { die("window \(c) is gone") }; return w }
  guard let w = windows().max(by: { $0.w * $0.h < $1.w * $1.h }) else { die("no window") }; return w }
typealias PostRec = @convention(c) (UnsafeMutableRawPointer, UnsafeMutablePointer<UInt8>) -> Int32
typealias PsnOf = @convention(c) (pid_t, UnsafeMutableRawPointer) -> Int32
typealias PostPid = @convention(c) (pid_t, CGEvent) -> Void
typealias SetLoc = @convention(c) (CGEvent, CGPoint) -> Void
let sky = dlopen("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight", RTLD_LAZY)
let any = UnsafeMutableRawPointer(bitPattern: -2)
func sym<T>(_ n: String, _ t: T.Type) -> T? { guard let p = dlsym(sky, n) ?? dlsym(any, n) else { return nil }; return unsafeBitCast(p, to: t) }
let postRec = sym("SLPSPostEventRecordTo", PostRec.self), psnOf = sym("GetProcessForPID", PsnOf.self)
let postPid = sym("SLEventPostToPid", PostPid.self), setLoc = sym("CGEventSetWindowLocation", SetLoc.self)
func focus(_ w: W, _ on: Bool) {
  guard let postRec, let psnOf else { die("focus call missing") }
  var psn: (UInt32, UInt32) = (0, 0)
  _ = withUnsafeMutablePointer(to: &psn) { psnOf(pid, $0) }
  func send(_ set: (inout [UInt8]) -> Void) {
    var b = [UInt8](repeating: 0, count: 0x100); b[0x04] = 0xf8
    withUnsafeBytes(of: UInt32(w.id)) { for i in 0..<4 { b[0x3c + i] = $0[i] } }
    set(&b)
    _ = withUnsafeMutablePointer(to: &psn) { p in postRec(p, &b) }
  }
  send { $0[0x08] = 0x0d; $0[0x8a] = on ? 1 : 2 }
  usleep(60000)
}
func makeKey(_ w: W) {
  guard let postRec, let psnOf else { die("focus call missing") }
  var psn: (UInt32, UInt32) = (0, 0)
  _ = withUnsafeMutablePointer(to: &psn) { psnOf(pid, $0) }
  for k: UInt8 in [1, 2] {
    var b = [UInt8](repeating: 0, count: 0x100); b[0x04] = 0xf8; b[0x08] = k; b[0x3a] = 0x10
    for i in 0x20..<0x30 { b[i] = 0xff }
    withUnsafeBytes(of: UInt32(w.id)) { for i in 0..<4 { b[0x3c + i] = $0[i] } }
    _ = withUnsafeMutablePointer(to: &psn) { p in postRec(p, &b) }
  }
  usleep(200000)
}
func post(_ e: CGEvent) { if let postPid { postPid(pid, e) } else { e.postToPid(pid) } }
let src = CGEventSource(stateID: .privateState)
func mouse(_ t: CGEventType, _ w: W, _ x: Double, _ y: Double, _ c: Int64, _ num: Int64) {
  let p = CGPoint(x: w.x + x, y: w.y + y)
  let ns: NSEvent.EventType = t == .leftMouseDown ? .leftMouseDown : t == .leftMouseUp ? .leftMouseUp : t == .leftMouseDragged ? .leftMouseDragged : .mouseMoved
  guard let n = NSEvent.mouseEvent(with: ns, location: NSPoint(x: x, y: w.h - y), modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: Int(w.id), context: nil, eventNumber: Int(num), clickCount: Int(c), pressure: t == .leftMouseUp ? 0 : 1), let e = n.cgEvent else { die("event") }
  e.location = p
  e.setIntegerValueField(.mouseEventWindowUnderMousePointer, value: w.id)
  e.setIntegerValueField(.mouseEventWindowUnderMousePointerThatCanHandleThisEvent, value: w.id)
  e.setIntegerValueField(.mouseEventClickState, value: c)
  setLoc?(e, CGPoint(x: x, y: y)); post(e); usleep(30000)
}
func click(_ w: W, _ n: [Double], _ count: Int) {
  let num = Int64.random(in: 1000...9000)
  mouse(.mouseMoved, w, n[0], n[1], 0, num)
  for c in 1...count { mouse(.leftMouseDown, w, n[0], n[1], Int64(c), num); mouse(.leftMouseUp, w, n[0], n[1], Int64(c), num) }
}
func drag(_ w: W, _ n: [Double]) {
  let num = Int64.random(in: 1000...9000)
  mouse(.mouseMoved, w, n[0], n[1], 0, num); mouse(.leftMouseDown, w, n[0], n[1], 1, num)
  for i in 1...14 { let f = Double(i) / 14; mouse(.leftMouseDragged, w, n[0] + (n[2] - n[0]) * f, n[1] + (n[3] - n[1]) * f, 1, num) }
  mouse(.leftMouseUp, w, n[2], n[3], 1, num)
}
func menuItem(_ path: [String]) -> AXUIElement {
  guard let bar = get(ax, "AXMenuBar") else { die("no menu bar") }
  var cur = bar as! AXUIElement
  for (i, p) in path.enumerated() {
    let list = i == 0 ? kids(cur) : kids(cur).flatMap { kids($0) }
    guard let m = list.first(where: { title($0) == p }) else { die("no menu item \(p); there are: " + list.map(title).filter { !$0.isEmpty }.joined(separator: ", ")) }
    cur = m }
  return cur
}
func key(_ code: CGKeyCode, _ f: CGEventFlags) {
  for d in [true, false] { let e = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: d)!; e.flags = f; post(e); usleep(30000) }
}
func tree(_ e: AXUIElement, _ d: Int) {
  if d > 7 { return }
  let r = (get(e, "AXRole") as? String) ?? "", v = get(e, "AXValue").map { "\($0)" } ?? ""
  let en = (get(e, "AXEnabled") as? Bool) == false ? " off" : ""
  if r != "AXMenuBar" { out(String(repeating: " ", count: d) + r + " '" + title(e) + "' " + String(v.prefix(60)) + en); kids(e).forEach { tree($0, d + 1) } }
}
let front0 = NSWorkspace.shared.frontmostApplication?.localizedName ?? "?"
let quiet = ["windows", "id", "ticks", "tree", "press", "row"].contains(a.first ?? "")
if !quiet && !app.isActive { focus(biggest(), true); if chosen != nil { usleep(200000) } }
let nums = a.dropFirst().compactMap { Double($0) }
switch a.first ?? "" {
case "windows": windows().forEach { out("\($0.id) \(Int($0.x)),\(Int($0.y)) \(Int($0.w))x\(Int($0.h))") }
case "id": out("\(mainWindow().id)")
case "click": click(mainWindow(), nums, 1)
case "double": click(mainWindow(), nums, 2)
case "drag": drag(mainWindow(), nums)
case "menu":
  makeKey(mainWindow())
  let m = menuItem(Array(a.dropFirst()))
  if (get(m, "AXEnabled") as? Bool) == false { die("menu item is off") }
  out("\(AXUIElementPerformAction(m, "AXPress" as CFString).rawValue)")
case "ticks":
  if !app.isActive { focus(mainWindow(), true); makeKey(mainWindow()) }
  kids(menuItem([a[1]])).flatMap { kids($0) }.forEach { if !title($0).isEmpty { out(((get($0, "AXMenuItemMarkChar") as? String) ?? " ") + " " + title($0) + ((get($0, "AXEnabled") as? Bool) == false ? " (off)" : "")) } }
case "key": key(CGKeyCode(nums[0]), a.contains("shift") ? .maskShift : a.contains("cmd") ? .maskCommand : a.contains("alt") ? .maskAlternate : [])
case "press":
  func find(_ e: AXUIElement) -> AXUIElement? { if (get(e, "AXRole") as? String) == "AXButton" && title(e) == a[1] { return e }; for k in kids(e) where (get(k, "AXRole") as? String) != "AXMenuBar" { if let r = find(k) { return r } }; return nil }
  guard let b = axWindows().lazy.compactMap({ find($0) }).first else { die("no button \(a[1])") }
  out("\(AXUIElementPerformAction(b, "AXPress" as CFString).rawValue)")
case "row":
  func has(_ e: AXUIElement) -> Bool { (get(e, "AXValue") as? String) == a[1] || kids(e).contains { has($0) } }
  func rows(_ e: AXUIElement) -> [AXUIElement] { (get(e, "AXRole") as? String) == "AXRow" ? [e] : kids(e).flatMap { rows($0) } }
  guard let r = axWindows().flatMap({ rows($0) }).first(where: { has($0) }) else { die("no row \(a[1])") }
  out("\(AXUIElementSetAttributeValue(r, "AXSelected" as CFString, kCFBooleanTrue).rawValue)")
case "release": focus(biggest(), false)
case "tree": axWindows().forEach { tree($0, 0) }
default: die("commands: windows id click double drag menu ticks key tree")
}
usleep(150000)
let front1 = NSWorkspace.shared.frontmostApplication?.localizedName ?? "?"
if front1 != front0 { out("front app changed: \(front0) -> \(front1)") }
