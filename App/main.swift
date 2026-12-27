import Cocoa
import WebKit

// TV&Chill – Mac-Fenster um seite/index.html.
// Die App baut das Programm nicht selbst. Das macht GitHub jeden Tag von allein.
// Die App zeigt den Stand, hält ihn für unterwegs ohne Internet vor und kann ein Update anstoßen.

final class AppDelegate: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler, NSMenuItemValidation {
    private var window: NSWindow!
    private var webView: WKWebView!
    private let info = Bundle.main.infoDictionary ?? [:]
    private lazy var basis: URL = {
        // Für Tests: TVCHILL_BASIS zeigt auf einen Probe-Ordner oder eine Probe-Adresse
        if let t = ProcessInfo.processInfo.environment["TVCHILL_BASIS"], let u = URL(string: t) { return u }
        return URL(string: info["TVChillAdresse"] as? String ?? "")!
    }()
    private var projekt: String { info["TVChillProjekt"] as? String ?? "" }
    private lazy var speicher: URL = {
        let name = ProcessInfo.processInfo.environment["TVCHILL_BASIS"] == nil ? "TV-Chill" : "TV-Chill-Test"
        let d = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent(name)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }()
    private lazy var session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest = 20
        c.timeoutIntervalForResource = 60
        c.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: c)
    }()

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        menue()
        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(self, name: "app")
        let b = String(data: try! JSONSerialization.data(withJSONObject: [basis.absoluteString]), encoding: .utf8)!
        cfg.userContentController.addUserScript(WKUserScript(source: "window.TVCHILL_BASIS=\(b)[0];", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        let bg = NSColor(srgbRed: 0.039, green: 0.039, blue: 0.043, alpha: 1)
        webView = WKWebView(frame: .zero, configuration: cfg)
        webView.uiDelegate = self
        webView.navigationDelegate = self
        webView.underPageBackgroundColor = bg

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1240, height: 840),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "TV&Chill"
        window.contentView = webView
        window.isReleasedWhenClosed = false
        window.minSize = NSSize(width: 520, height: 480)
        window.appearance = NSAppearance(named: .darkAqua)
        window.titlebarAppearsTransparent = true
        window.backgroundColor = bg
        window.setFrameAutosaveName("TVChillFenster")
        if !window.setFrameUsingName("TVChillFenster") { window.center() }
        window.makeKeyAndOrderFront(nil)
        if let html = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "seite") {
            webView.loadFileURL(html, allowingReadAccessTo: html.deletingLastPathComponent())
        }
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }

    // MARK: Nachrichten aus der Seite
    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let d = message.body as? [String: Any], let cmd = d["cmd"] as? String, let id = d["id"] as? Int else { return }
        switch cmd {
        case "holen": holen(id, d["pfad"] as? String ?? "")
        case "kopieren":
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(d["text"] as? String ?? "", forType: .string)
            antwort(id, true, "ok")
        case "anstossen": anstossen(id)
        default: antwort(id, false, "Unbekannter Befehl")
        }
    }
    private func antwort(_ id: Int, _ ok: Bool, _ text: String, _ ausSpeicher: Bool = false) {
        guard let j = try? JSONSerialization.data(withJSONObject: [text]), let s = String(data: j, encoding: .utf8) else { return }
        DispatchQueue.main.async { self.webView.evaluateJavaScript("window.__antwort(\(id),\(ok),\(s)[0],\(ausSpeicher))", completionHandler: nil) }
    }

    /// Lädt eine Datei von der Adresse. Klappt das nicht, kommt der letzte gespeicherte Stand.
    private func holen(_ id: Int, _ pfad: String) {
        let erlaubt = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyz0123456789-./")
        guard !pfad.isEmpty, !pfad.contains(".."), !pfad.hasPrefix("/"), pfad.unicodeScalars.allSatisfy(erlaubt.contains) else { return antwort(id, false, "Falscher Pfad") }
        let datei = speicher.appendingPathComponent(pfad.replacingOccurrences(of: "/", with: "_"))
        session.dataTask(with: basis.appendingPathComponent(pfad)) { data, resp, _ in
            let code = (resp as? HTTPURLResponse)?.statusCode ?? (self.basis.isFileURL ? 200 : 0)
            if let data, code == 200, (try? JSONSerialization.jsonObject(with: data)) != nil, let t = String(data: data, encoding: .utf8) {
                try? data.write(to: datei, options: .atomic)
                return self.antwort(id, true, t)
            }
            if let t = try? String(contentsOf: datei, encoding: .utf8) { return self.antwort(id, true, t, true) }
            self.antwort(id, false, "Nicht erreichbar")
        }.resume()
    }

    /// Startet das Update bei GitHub. Dafür nutzt die App das Werkzeug „gh“, das schon angemeldet ist.
    private func anstossen(_ id: Int) {
        guard let gh = ["/opt/homebrew/bin/gh", "/usr/local/bin/gh"].first(where: FileManager.default.isExecutableFile) else {
            return antwort(id, false, "Dafür fehlt das GitHub-Werkzeug auf diesem Mac. Das tägliche Update läuft trotzdem von allein.")
        }
        DispatchQueue.global().async {
            // Falls GitHub den Zeitplan abgeschaltet hat, zuerst wieder einschalten
            _ = self.starte(gh, ["workflow", "enable", "programm.yml", "-R", self.projekt])
            let r = self.starte(gh, ["workflow", "run", "programm.yml", "-R", self.projekt])
            if r.ok { return self.antwort(id, true, "ok") }
            let t = r.text.lowercased()
            let grund = t.contains("auth") || t.contains("login") || t.contains("401") ? "Dieser Mac ist bei GitHub nicht mehr angemeldet. Sag Claude: Melde mich bei GitHub neu an."
                : t.contains("connect") || t.contains("dial") || t.contains("lookup") ? "GitHub ist gerade nicht erreichbar. Prüf kurz dein Internet."
                : "Das Update ließ sich nicht starten. Versuch es in ein paar Minuten nochmal."
            self.antwort(id, false, grund)
        }
    }
    private func starte(_ pfad: String, _ args: [String]) -> (ok: Bool, text: String) {
        let p = Process(), aus = Pipe()
        p.executableURL = URL(fileURLWithPath: pfad); p.arguments = args
        p.standardOutput = aus; p.standardError = aus; p.standardInput = FileHandle.nullDevice
        var env = ProcessInfo.processInfo.environment; env["GH_PROMPT_DISABLED"] = "1"; env["NO_COLOR"] = "1"; p.environment = env
        do { try p.run() } catch { return (false, error.localizedDescription) }
        DispatchQueue.global().asyncAfter(deadline: .now() + 40) { if p.isRunning { p.terminate() } }
        let d = aus.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
        return (p.terminationStatus == 0, String(data: d, encoding: .utf8) ?? "")
    }

    // MARK: Links nur im Browser öffnen, das Fenster bleibt immer bei der App
    func webView(_ webView: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if a.request.url?.isFileURL == true { return decisionHandler(.allow) }
        if a.navigationType == .linkActivated, let u = a.request.url { NSWorkspace.shared.open(u) }
        decisionHandler(.cancel)
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    // MARK: Design-Zentrale – Farben und Schriften live übernehmen
    private var themeSource: DispatchSourceFileSystemObject?
    private var themeURL: URL { FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Design/theme.json") }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { farben(); farbenBeobachten() }
    private func farben() {
        guard let d = try? Data(contentsOf: themeURL), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return }
        var css = ""
        for (k, v) in [("bg", "bg"), ("surface", "surface"), ("surface2", "surface2"), ("text", "text"), ("muted", "soft"), ("primary", "blue"), ("secondary", "blued"), ("signal", "red"), ("warn", "amber")] {
            if let s = j[k] as? String, s.range(of: "^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$", options: .regularExpression) != nil { css += "--\(v):\(s);" }
        }
        for (k, v) in [("headFont", "head"), ("bodyFont", "body")] {
            if let f = j[k] as? String, f.range(of: "^[\\p{L}0-9 .-]{1,60}$", options: .regularExpression) != nil { css += "--\(v):'\(f)',-apple-system,system-ui,sans-serif;" }
        }
        guard !css.isEmpty, let q = try? JSONSerialization.data(withJSONObject: [":root{\(css)}"]), let s = String(data: q, encoding: .utf8) else { return }
        webView.evaluateJavaScript("(()=>{let s=document.getElementById('ci-theme');if(!s){s=document.createElement('style');s.id='ci-theme';document.head.appendChild(s)}s.textContent=\(s)[0]})()", completionHandler: nil)
    }
    private func farbenBeobachten() {
        themeSource?.cancel(); themeSource = nil
        guard FileManager.default.fileExists(atPath: themeURL.path) else { return }
        let fd = open(themeURL.path, O_EVTONLY); guard fd >= 0 else { return }
        let s = DispatchSource.makeFileSystemObjectSource(fileDescriptor: fd, eventMask: [.write, .delete, .rename, .extend], queue: .main)
        s.setEventHandler { [weak self] in DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { self?.farben(); self?.farbenBeobachten() } }
        s.setCancelHandler { close(fd) }
        s.resume(); themeSource = s
    }

    // MARK: Menü
    private func js(_ s: String) { webView.evaluateJavaScript(s, completionHandler: nil) }
    @objc private func neuLaden() { js("tvchill.laden()") }
    @objc private func adresseKopieren() { js("tvchill.kopieren()") }
    @objc private func suchen() { js("tvchill.suche()") }
    @objc private func updateStarten() { js("tvchill.anstossen()") }
    func validateMenuItem(_ m: NSMenuItem) -> Bool { true }
    private func menue() {
        let haupt = NSMenu()
        func menu(_ titel: String, _ punkte: [NSMenuItem]) { let i = NSMenuItem(), m = NSMenu(title: titel); punkte.forEach(m.addItem); i.submenu = m; haupt.addItem(i) }
        func p(_ t: String, _ a: Selector?, _ k: String = "", _ mods: NSEvent.ModifierFlags = .command, ziel: AnyObject? = nil) -> NSMenuItem {
            let i = NSMenuItem(title: t, action: a, keyEquivalent: k); i.keyEquivalentModifierMask = mods; i.target = ziel; return i
        }
        menu("TV&Chill", [p("Über TV&Chill", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), .separator(),
                            p("TV&Chill ausblenden", #selector(NSApplication.hide(_:)), "h"), p("Andere ausblenden", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]), .separator(),
                            p("TV&Chill beenden", #selector(NSApplication.terminate(_:)), "q")])
        menu("Programm", [p("Neu laden", #selector(neuLaden), "r", ziel: self), p("Update jetzt starten", #selector(updateStarten), "u", ziel: self), .separator(),
                          p("Adresse kopieren", #selector(adresseKopieren), "c", [.command, .shift], ziel: self)])
        menu("Bearbeiten", [p("Ausschneiden", #selector(NSText.cut(_:)), "x"), p("Kopieren", #selector(NSText.copy(_:)), "c"), p("Einsetzen", #selector(NSText.paste(_:)), "v"),
                            p("Alles auswählen", #selector(NSText.selectAll(_:)), "a"), .separator(), p("Suchen", #selector(suchen), "f", ziel: self)])
        let f = NSMenu(title: "Fenster")
        [p("Im Dock ablegen", #selector(NSWindow.performMiniaturize(_:)), "m"), p("Schließen", #selector(NSWindow.performClose(_:)), "w"), p("Vollbild", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])].forEach(f.addItem)
        let fi = NSMenuItem(); fi.submenu = f; haupt.addItem(fi)
        NSApp.mainMenu = haupt; NSApp.windowsMenu = f
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.run()
