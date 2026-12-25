import AppKit
import WebKit

final class RadioApp: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    private let home = URL(string: "http://127.0.0.1:8000/")!
    private let server = Process()
    private var window: NSWindow!
    private var web: WKWebView!
    private var closing = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let appItem = NSMenuItem()
        menu.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit Open Radio", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        let editItem = NSMenuItem()
        menu.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        for (title, action, key) in [("Cut", "cut:", "x"), ("Copy", "copy:", "c"),
                                     ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")] {
            edit.addItem(withTitle: title, action: NSSelectorFromString(action), keyEquivalent: key)
        }
        editItem.submenu = edit
        NSApp.mainMenu = menu

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 680, height: 540),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Open Radio"
        window.minSize = NSSize(width: 350, height: 360)
        window.center()
        window.setFrameAutosaveName("Open Radio")
        web = WKWebView(frame: .zero)
        web.navigationDelegate = self
        web.uiDelegate = self
        window.contentView = web
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        let resources = Bundle.main.resourceURL!
        if let project = Bundle.main.object(forInfoDictionaryKey: "RadioProject") as? String,
           let python = Bundle.main.object(forInfoDictionaryKey: "RadioPython") as? String {
            server.currentDirectoryURL = URL(fileURLWithPath: project)
            server.executableURL = URL(fileURLWithPath: python)
            server.arguments = ["-u", "server.py"]
        } else if let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first {
            server.currentDirectoryURL = resources.appendingPathComponent("radio")
            server.executableURL = resources.appendingPathComponent("python/bin/python3")
            server.arguments = ["-B", "-s", "-u", "server.py", "--data-dir",
                                support.appendingPathComponent("Open Radio").path]
        } else {
            return fail("Missing Open Radio configuration.")
        }
        let output = Pipe()
        server.standardOutput = output
        server.standardError = FileHandle.nullDevice
        server.terminationHandler = { [weak self] _ in
            DispatchQueue.main.async {
                guard let self, !self.closing else { return }
                self.fail("Could not start Open Radio. Check the project folder and port 8000.")
            }
        }
        output.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            handle.readabilityHandler = nil
            if !data.isEmpty {
                DispatchQueue.main.async { self?.loadRadio() }
            }
        }
        do { try server.run() }
        catch { fail(error.localizedDescription) }
    }

    private func loadRadio() {
        guard !closing else { return }
        web.load(URLRequest(url: home, cachePolicy: .reloadIgnoringLocalCacheData))
    }

    private func fail(_ message: String) {
        guard !closing else { return }
        closing = true
        let alert = NSAlert()
        alert.messageText = "Open Radio"
        alert.informativeText = message
        alert.runModal()
        NSApp.terminate(nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) {
        closing = true
        if server.isRunning { server.terminate() }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.host == home.host && url.port == home.port && url.scheme == home.scheme {
            decisionHandler(.allow)
        } else {
            if action.navigationType == .linkActivated && ["https", "http"].contains(url.scheme ?? "") {
                NSWorkspace.shared.open(url)
            }
            decisionHandler(.cancel)
        }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "OK")
        alert.addButton(withTitle: "Cancel")
        alert.beginSheetModal(for: window) { response in completionHandler(response == .alertFirstButtonReturn) }
    }
}

let app = NSApplication.shared
let delegate = RadioApp()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
