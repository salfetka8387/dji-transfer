// Signed-in Telegram Desktop only. No account data, clipboard, message text or external network.
import AppKit
import Vision
import ApplicationServices
import Foundation

struct Request: Decodable {
    let action: String
    let sizes: [String:Int64]?
    let names: [String]
    let anchors: [String]
    let inbox: String
}
func stop(_ reason: String) -> Never {
    print("stop " + reason)
    exit(2)
}
func require(_ ok: Bool, _ reason: String) {
    if !ok { stop(reason) }
}
func wait(_ seconds: Double) { Thread.sleep(forTimeInterval: seconds) }
typealias Element = AXUIElement
func attr(_ e: Element, _ k: String) -> CFTypeRef? {
    var v: CFTypeRef?
    AXUIElementCopyAttributeValue(e, k as CFString, &v)
    return v
}
func text(_ e: Element, _ k: String) -> String { attr(e, k) as? String ?? "" }
func title(_ e: Element) -> String { text(e, "AXTitle") }
func role(_ e: Element) -> String { text(e, "AXRole") }
func ident(_ e: Element) -> String { text(e, "AXIdentifier") }
func children(_ e: Element) -> [Element] { attr(e, "AXChildren") as? [Element] ?? [] }
func rect(_ e: Element) -> CGRect {
    var p = CGPoint.zero, s = CGSize.zero
    if let v = attr(e,"AXPosition"), CFGetTypeID(v) == AXValueGetTypeID() {
        AXValueGetValue(v as! AXValue, .cgPoint, &p)
    }
    if let v = attr(e,"AXSize"), CFGetTypeID(v) == AXValueGetTypeID() {
        AXValueGetValue(v as! AXValue, .cgSize, &s)
    }
    return CGRect(origin:p, size:s)
}
func normalized(_ v: String) -> String {
    String(v.unicodeScalars.filter { $0.properties.generalCategory != .format })
}
func savedTitle(_ s: String) -> Bool {
    let value = normalized(s)
    return ["Saved Messages","Избранное","收藏夹","收藏夾"].contains {
        value.hasPrefix($0 + " @ ") || value == $0 || value == $0 + " (Telegram)"
    }
}
func groupCount(_ height: CGFloat, _ tagged: Bool) -> Int {
    let rows = (height - 68 - (tagged ? 43 : 0)) / 58
    if rows < 0 || rows > 9 || abs(rows - rows.rounded()) > 0.05 { return 0 }
    return Int(rows.rounded()) + 1
}

// Compare the menu's reaction choices to the system's own TV glyph in memory.
func tv(_ pic: NSBitmapImageRep) -> CGPoint? {
    guard let font = NSFont(name:"Apple Color Emoji",size:42) else { return nil }
    let raw = NSImage(size:NSSize(width:60,height:60))
    raw.lockFocus()
    NSColor.black.setFill()
    NSRect(x:0,y:0,width:60,height:60).fill()
    let glyph = NSAttributedString(string:"📺", attributes:[.font:font])
    glyph.draw(at: NSPoint(x:(60-glyph.size().width)/2,y:(60-glyph.size().height)/2))
    raw.unlockFocus()
    guard let data = raw.tiffRepresentation, let ref = NSBitmapImageRep(data:data) else { return nil }
    let scale = Double(pic.pixelsWide)/269
    guard scale == 1 || scale == 2, pic.pixelsHigh > 230*Int(scale) else { return nil }
    var scores: [(Double,CGPoint)] = []
    for slot in 0..<6 {
        let x = 29.5+35*Double(slot)
        var best = (255.0, CGPoint.zero)
        for y in 43...72 {
            var diff = 0.0
            for i in stride(from:-19, through:19, by:3) {
                for j in stride(from:-19, through:19, by:3) {
                    let k = Double(ref.pixelsWide)/70
                    guard let a = ref.colorAt(x:ref.pixelsWide/2+Int(Double(i)*k),
                        y:ref.pixelsHigh/2+Int(Double(j)*k))?.usingColorSpace(.sRGB),
                          let b = pic.colorAt(x:Int((x+Double(i)/2)*scale),
                        y:Int((Double(y)+Double(j)/2)*scale))?.usingColorSpace(.sRGB) else { return nil }
                    diff += abs(a.redComponent-b.redComponent) + abs(a.greenComponent-b.greenComponent)
                        + abs(a.blueComponent-b.blueComponent)
                }
            }
            let score = diff*255/(13*13*3)
            if score < best.0 { best = (score,CGPoint(x:x,y:Double(y))) }
        }
        scores.append(best)
    }
    scores.sort { $0.0 < $1.0 }
    return scores[0].0 < 25 && scores[1].0-scores[0].0 > 16 ? scores[0].1 : nil
}

if CommandLine.arguments.contains("--test") {
    require(savedTitle("\u{200e}\u{2068}Saved Messages\u{2069} @ Demo (Telegram)") &&
            !savedTitle("Demo Saved Messages @ Demo") && !savedTitle("Saved Messages test"), "title")
    require(sizeMatches("3623,9 MB",3800000000) && !sizeMatches("3623,9 MB",3700000000)
            && !sizeMatches("0 MB",1024), "size")
    require(groupCount(169,true) == 2 && groupCount(285,true) == 4 &&
            groupCount(590,false) == 10 && groupCount(622,true) == 0, "height")
    print("ok")
    exit(0)
}
guard let request = try? JSONDecoder().decode(Request.self, from: FileHandle.standardInput.readDataToEndOfFile()),
      ["download","inspect","tag","check"].contains(request.action), !request.names.isEmpty,
      request.names.count <= 2000 else { stop("request") }
require(AXIsProcessTrusted(), "access")
let apps = NSRunningApplication.runningApplications(withBundleIdentifier:"com.tdesktop.Telegram")
    .filter { $0.activationPolicy == .regular }
require(apps.count == 1,"app")
let app = apps[0], ax = AXUIElementCreateApplication(app.processIdentifier)
func windows() -> [Element] {
    (attr(ax,"AXWindows") as? [Element] ?? []).filter {
        let sub = children($0)
        return !(sub.count == 1 && ident(sub[0]) == "InputSource" && rect($0).width < 100)
    }
}
func focused() {
    require(app.isActive && NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier, "focus")
}
func key(_ code: CGKeyCode, _ flags: CGEventFlags = [], _ input: String = "") {
    focused()
    for down in [true,false] {
        guard let e = CGEvent(keyboardEventSource:nil, virtualKey:code,keyDown:down) else { stop("event") }
        e.flags = flags
        if !input.isEmpty {
            let chars = Array(input.utf16)
            e.keyboardSetUnicodeString(stringLength:chars.count, unicodeString:chars)
        }
        e.post(tap:.cghidEventTap)
    }
    wait(0.16)
}
func mouse(_ p: CGPoint, right: Bool) {
    for type in [CGEventType.mouseMoved, right ? .rightMouseDown : .leftMouseDown, right ? .rightMouseUp : .leftMouseUp] {
        focused()
        guard let e = CGEvent(mouseEventSource:nil,mouseType:type,mouseCursorPosition:p,
                              mouseButton:right ? .right : .left) else { stop("event") }
        e.flags = []
        e.post(tap:.cghidEventTap)
        wait(0.06)
    }
    wait(0.45)
}
func press(_ e: Element) {
    focused()
    require(AXUIElementPerformAction(e,"AXPress" as CFString) == .success, "button")
    wait(0.4)
}
func history(_ win: Element) -> Element? {
    children(win).first { role($0) == "AXList" && ident($0).hasSuffix("HistoryView10ListWidgetE") }
}
func chat(_ single: Bool = true) -> Element {
    focused()
    let all = windows()
    let wins = all.filter { savedTitle(title($0)) && history($0) != nil }
    require(wins.count == 1 && (!single || all.count == 1), "chat")
    return wins[0]
}
func field(_ row: Element, _ name: String) -> String {
    if let v = children(row).first(where:{ ident($0) == name }) { return title(v) }
    return ""
}
struct Row {
    let name: String
    let frame: CGRect
    let element: Element
    let tagged: Bool
    let count: Int
}
let anchors = Set(request.anchors)
func rows(_ w: Element) -> [Row] {
    guard let list = history(w) else { stop("history") }
    var result: [Row] = []
    for item in children(list) {
        let name = field(item,"filename")
        guard anchors.contains(name) else { continue }
        let f = rect(item), reaction = field(item,"reactions")
        result.append(Row(name:name,frame:f,element:item,tagged:reaction.contains("📺"),
                          count:groupCount(f.height,!reaction.isEmpty)))
    }
    return result
}
func menuItem(_ menu: Element) -> Element? {
    children(menu).first { role($0) == "AXMenuItem" && ["Save As...", "Save As…", "Сохранить как…",
        "Сохранить как...", "另存为...", "另存为…"].contains(title($0)) }
}
func menuFor(_ row: Row, _ y: CGFloat) -> Element {
    let window = chat(), w = rect(window)
    require(CFEqual(chat(),window) && rect(row.element) == row.frame && field(row.element,"filename") == row.name
            && y > w.minY+150 && y < w.maxY-62 && row.frame.width > 305 && abs(row.frame.maxX-w.maxX) < 4, "layout")
    mouse(CGPoint(x:row.frame.maxX-94,y:y),right:true)
    _ = chat(false)
    let menus = windows().filter { menuItem($0) != nil }
    require(menus.count == 1 && rect(row.element) == row.frame, "menu")
    return menus[0]
}
func capture(_ id: Int) -> NSBitmapImageRep? {
    let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let url = dir.appendingPathComponent("menu.png")
    guard (try? FileManager.default.createDirectory(at:dir,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])) != nil else { return nil }
    defer { try? FileManager.default.removeItem(at:dir) }
    let p = Process()
    p.executableURL = URL(fileURLWithPath:"/usr/sbin/screencapture")
    p.arguments = ["-x","-o","-l\(id)",url.path]
    guard (try? p.run()) != nil else { return nil }
    p.waitUntilExit()
    guard p.terminationStatus == 0, let data = try? Data(contentsOf:url),
          let img = NSBitmapImageRep(data:data) else { return nil }
    return img
}

func applyTag(_ r: Row, _ y: CGFloat) {
    if r.tagged { return }
    require(field(r.element,"reactions").isEmpty &&
            ["Received","Read","Прочитано","Получено","已读","已收到"].contains(field(r.element,"delivery")), "pending")
    let menu = menuFor(r,y), box = rect(menu)
    defer { if app.isActive && windows().contains(where:{CFEqual($0,menu)}) { key(53) } }
    guard box.width == 269 && box.height > 230,
          let info = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
          let entry = info.first(where:{ ($0[kCGWindowOwnerPID as String] as? Int32) == app.processIdentifier }),
          let bounds = entry[kCGWindowBounds as String] as? NSDictionary,
          CGRect(dictionaryRepresentation:bounds) == box, let id = entry[kCGWindowNumber as String] as? Int
          else { return }
    guard let img = capture(id), let hit = tv(img) else { return }
    _ = chat(false)
    require(windows().contains(where:{CFEqual($0,menu)}) && menuItem(menu) != nil && rect(menu) == box &&
            rect(r.element) == r.frame && field(r.element,"filename") == r.name && field(r.element,"reactions").isEmpty, "changed")
    mouse(CGPoint(x:box.minX+hit.x, y:box.minY+hit.y),right:false)
}

func node(_ e: Element, _ id: String) -> Element? {
    if ident(e) == id { return e }
    guard ["AXWindow","AXSplitGroup","AXGroup","AXSheet"].contains(role(e)) else { return nil }
    for child in children(e) {
        if let match = node(child,id) { return match }
    }
    return nil
}
func save(_ menu: Element, _ todo: Set<String>) -> String? {
    guard let item = menuItem(menu) else { stop("menu") }
    press(item)
    for _ in 0..<12 {
        if windows().contains(where:{ident($0) == "save-panel"}) { break }
        wait(0.15)
    }
    _ = chat(false)
    guard let panel = windows().first(where:{ident($0) == "save-panel"}),
          let name = node(panel,"saveAsNameTextField"), let cancel = node(panel,"CancelButton"),
          let saveButton = node(panel,"OKButton") else { stop("sheet") }
    let n = text(name,"AXValue")
    if !todo.contains(n) || request.action == "inspect" {
        press(cancel)
        return todo.contains(n) ? n : nil
    }
    let folder = URL(fileURLWithPath:request.inbox, isDirectory:true)
    let out = folder.appendingPathComponent(n)
    guard folder.resolvingSymlinksInPath().path == folder.path,
          n == out.lastPathComponent, !FileManager.default.fileExists(atPath:out.path),
          node(panel,"GoToWindow") == nil, rect(panel).height > 50 else { press(cancel);return nil }
    key(5,[.maskCommand,.maskShift])
    wait(0.4)
    guard let field = node(panel,"PathTextField"), let focus = attr(ax,"AXFocusedUIElement"),
          CFEqual(focus,field) else { stop("path") }
    key(0,.maskCommand)
    let target = folder.path + "/"
    guard let next = attr(ax,"AXFocusedUIElement"), CFEqual(next,field) else { stop("path") }
    key(0,[],target)
    wait(0.5)
    guard text(field,"AXValue") == target, let active = attr(ax,"AXFocusedUIElement"),
          CFEqual(active,field), node(panel,"GoToWindow") != nil else { stop("path") }
    key(36)
    wait(0.55)
    _ = chat(false)
    guard node(panel,"GoToWindow") == nil, let popup = node(panel,"where popup"),
          text(popup,"AXValue") == folder.lastPathComponent, text(name,"AXValue") == n,
          !FileManager.default.fileExists(atPath:out.path),
          windows().contains(where:{CFEqual($0,panel)}) else { stop("target") }
    press(saveButton)
    wait(0.35)
    _ = chat()
    return n
}

func scroll(_ win: Element, _ amount: Int32) {
    require(CFEqual(chat(),win), "focus")
    guard let list = history(win),rect(list).width > 310,
          let event = CGEvent(scrollWheelEvent2Source:nil, units:.pixel, wheelCount:1,
                              wheel1:amount, wheel2:0, wheel3:0) else { stop("scroll") }
    event.location = CGPoint(x:rect(list).midX,y:rect(win).midY)
    event.flags = []
    event.post(tap:.cghidEventTap)
    wait(0.5)
}


// At standard Retina scale both diagonals and the gap must be visible.
// Unsupported themes/zoom and single ticks stay pending for manual confirmation.
func doubleTicks(_ image: CGImage, _ bottom: CGFloat, _ scale: CGFloat) -> Bool {
    guard scale == 2 else { return false }
    let bitmap = NSBitmapImageRep(cgImage:image)
    let x = image.width - 71
    let checks = [(-16,3),(-11,8),(-6,4),(-2,0),(3,-5),(7,-9),(0,7),(4,4),(9,0),(14,-5),(18,-9)]
    let spaces = [(-14,-6),(-5,-6),(3,0),(5,-2),(16,4)]
    for delta in -5...5 {
        let y = Int(bottom*scale)-33+delta
        func lit(_ point:(Int,Int)) -> Bool {
            guard let c = bitmap.colorAt(x:x+point.0,y:y+point.1)?.usingColorSpace(.sRGB) else { return false }
            return c.blueComponent>0.83 && c.greenComponent-c.redComponent>0.16 ||
                c.greenComponent-c.redComponent>0.25 && c.greenComponent>0.5
        }
        if checks.filter(lit).count >= 10 && spaces.filter(lit).isEmpty { return true }
    }
    return false
}

// A whole visible album must pass. A single accessible filename or an upload
// offset cannot verify a multipart recording. Only recognized file metadata
// is compared, and no image or chat text is returned to the dashboard.
func sizeMatches(_ value: String, _ bytes: Int64) -> Bool {
    let words = value.replacingOccurrences(of:",",with:".").split(whereSeparator:{$0.isWhitespace})
    guard words.count == 2, let amount = Double(words[0]), amount > 0,
          let unit = ["MB":1048576.0,"KB":1024.0,"B":1.0,"МБ":1048576.0,"КБ":1024.0][String(words[1])]
          else { return false }
    return abs(Double(bytes)-amount*unit) <= (unit == 1 ? 0 : unit/10+1)
}
func matchesAlbum(_ row: Row, _ win: Element, _ sizes: [String:Int64]) -> Bool {
    let box = rect(win), f = row.frame
    guard row.count == sizes.count, sizes.count == Set(request.names).count,
          Set(sizes.keys) == Set(request.names), let initialSize = sizes[row.name],
          sizeMatches(field(row.element,"file_size"),initialSize),
          ["Received","Read","Прочитано","Получено","已读","已收到"].contains(field(row.element,"delivery")),
          f.minY >= box.minY+145, f.maxY <= box.maxY-49, abs(f.maxX-box.maxX) < 3,
          let info = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
          let entry = info.first(where:{
            guard ($0[kCGWindowOwnerPID as String] as? Int32) == app.processIdentifier,
                  let bounds = $0[kCGWindowBounds as String] as? NSDictionary else { return false }
            return CGRect(dictionaryRepresentation:bounds) == box
          }), let id = entry[kCGWindowNumber as String] as? Int else { return false }
    guard let image = capture(id)?.cgImage else { return false }
    let scale = Double(image.width)/Double(box.width)
    guard (scale == 1 || scale == 2), abs(CGFloat(image.height)-scale*box.height)<2,
          let cropped = image.cropping(to:CGRect(x:(f.minX-box.minX)*scale,y:(f.minY-box.minY)*scale,
                            width:f.width*scale,height:f.height*scale)) else { return false }
    guard doubleTicks(image, f.maxY-box.minY, scale) else { return false }
    let ocr = VNRecognizeTextRequest()
    ocr.usesLanguageCorrection = false
    ocr.recognitionLevel = .accurate
    guard (try? VNImageRequestHandler(cgImage:cropped).perform([ocr])) != nil else { return false }
    let lines: [(String,Double,Double)] = (ocr.results ?? []).compactMap {
        guard let best = $0.topCandidates(1).first, best.confidence >= 0.95 else { return nil }
        return (best.string, (1-$0.boundingBox.midY)*f.height,$0.boundingBox.minX*f.width)
    }
    var names = Set<String>()
    for i in 0..<row.count {
        let label = lines.filter { abs($0.1-(Double(i)*58+27)) < 7 }
        guard label.count == 1, let first = label.first, let n = sizes[first.0], !names.contains(first.0),
              (i != 0 || first.0 == row.name) else { return false }
        let lengths = lines.filter { abs($0.1-first.1-23)<5 && abs($0.2-first.2)<5 }
        guard lengths.count == 1, sizeMatches(lengths[0].0,n) else { return false }
        names.insert(first.0)
    }
    return names == Set(request.names) && rect(row.element) == f && field(row.element,"filename") == row.name &&
        CFEqual(chat(),win) && rect(win) == box
}

if request.action == "check" {
    let window = chat(), candidates = rows(window)
    guard candidates.count == 1, let row = candidates.first, let sizes = request.sizes,
          matchesAlbum(row,window,sizes) else { stop("unconfirmed") }
    for i in request.names.indices { print("ok \(i)") }
    exit(0)
}
_ = app.activate(options:[])
wait(0.55)
let initial = windows()
require(initial.count == 1 && role(initial[0]) == "AXWindow", "app")
if !savedTitle(title(initial[0])) {
    key(29,.maskCommand)
    wait(0.7)
}
let saved = chat()
let account = title(saved)
var remaining = Set(request.names)
var attempted = Set<String>()
var lastFrame = CGRect.zero
var stuck = 0
func report(_ n: String) {
    if let index = request.names.firstIndex(of:n) {
        print("ok \(index)")
        fflush(stdout)
        remaining.remove(n)
        if request.action == "tag" { remaining.removeAll() }
    }
}
for _ in 0..<150 {
    if remaining.isEmpty { break }
    let w = chat()
    require(CFEqual(w,saved) && title(w) == account, "account")
    let box = rect(w)
    let visible = rows(w)
    var handled = false
    for item in visible.reversed() {
        if remaining.isEmpty { break }
        guard visible.filter({$0.name == item.name}).count == 1 else { continue }
        guard item.frame.minY < box.maxY - 70 && item.frame.maxY > box.minY + 155 else { continue }
        if request.action == "tag" {
            if !remaining.contains(item.name) || attempted.contains(item.name) { continue }
            if item.tagged { report(item.name); continue }
            let y = item.frame.minY+28
            guard y > box.minY+150 && y < box.maxY-62 else { continue }
            attempted.insert(item.name)
            applyTag(item,y)
            if rows(chat()).contains(where:{$0.name == item.name && $0.tagged}) { report(item.name) }
            handled = true
            break
        }
        guard item.count > 0 else { continue }
        let stem = item.name.components(separatedBy:".zip.")[0]
        let prefix = (stem as NSString).deletingPathExtension + "."
        let wanted = remaining.filter { $0.hasPrefix(prefix) }
        if wanted.isEmpty { continue }
        for index in 0..<item.count {
            let id = item.name + "#" + String(index)
            let y = item.frame.minY+28+CGFloat(index*58)
            if attempted.contains(id) || y <= box.minY+150 || y >= box.maxY-62 { continue }
            attempted.insert(id)
            if let result = save(menuFor(item,y),wanted) { report(result) }
            handled = true
            break
        }
        if handled { break }
    }
    if handled { continue }
    if remaining.isEmpty || request.action == "tag" { break }
    guard let history = history(w), let first = children(history).first else { break }
    let current = rect(first)
    stuck = lastFrame == current ? stuck+1 : 0
    if stuck >= 3 { break }
    lastFrame = current
    scroll(w,Int32(max(70,min(450,box.height-290))))
}
if !remaining.isEmpty { stop("missing") }
