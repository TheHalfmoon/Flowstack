import AppKit
import WebKit

// Runs only a bundled Python entry point through a separately installed interpreter.
final class Host: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKDownloadDelegate {
    private var window: NSWindow!
    private var web: WKWebView!
    private var process: Process?
    private var control: Pipe?
    private var address: URL?
    private var closing = false
    private let verifying = CommandLine.arguments.contains("--verify-window")
    private var checkStarted = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let bar = NSMenu()
        let appItem = NSMenuItem()
        let fileItem = NSMenuItem()
        let editItem = NSMenuItem()
        bar.addItem(appItem)
        bar.addItem(fileItem)
        bar.addItem(editItem)
        let app = NSMenu(title: "Flowstack")
        app.addItem(withTitle: "Quit Flowstack", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = NSMenu(title: "File")
        file.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = NSMenu(title: "Edit")
        for (label, action, key) in [("Undo","undo:","z"),("Cut","cut:","x"),("Copy","copy:","c"),("Paste","paste:","v"),("Select All","selectAll:","a")] {
            edit.addItem(withTitle: label, action: Selector(action), keyEquivalent: key)
        }
        appItem.submenu = app
        fileItem.submenu = file
        editItem.submenu = edit
        NSApp.mainMenu = bar
        window = NSWindow(contentRect: NSRect(x:0,y:0,width:1180,height:820),
                          styleMask: [.titled,.closable,.resizable,.miniaturizable], backing:.buffered, defer:false)
        window.isReleasedWhenClosed = false
        window.title = "Flowstack"
        window.minSize = NSSize(width:600,height:450)
        window.center()
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: .zero, configuration: configuration)
        web.uiDelegate = self
        web.navigationDelegate = self
        window.contentView = web
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        launch()
    }

    private func launch() {
        let testPython = ProcessInfo.processInfo.environment["FLOWSTACK_WINDOW_TEST_PYTHON"]
        let installed = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3",
                          "/Library/Frameworks/Python.framework/Versions/Current/bin/python3", "/usr/bin/python3"]
        let candidates = verifying ? testPython.map { [$0] } ?? installed : installed
        guard let python = candidates.first(where: { FileManager.default.isExecutableFile(atPath:$0) }),
              let runtime = Bundle.main.resourceURL?.appendingPathComponent("runtime/mac_host.py") else {
            fail("Install Python 3.11 or newer and reopen Flowstack.")
            return
        }
        let child = Process()
        let input = Pipe()
        let output = Pipe()
        child.executableURL = URL(fileURLWithPath:python)
        child.arguments = ["-B","-E","-s","-X","utf8",runtime.path]
        if verifying {
            // The verification entry point never opens the operator's default workspace.
            guard let root = ProcessInfo.processInfo.environment["FLOWSTACK_WINDOW_TEST_ROOT"],
                  root.hasPrefix("/") else {
                fail("Specify a new absolute directory for the window check.")
                return
            }
            do {
                try FileManager.default.createDirectory(atPath:root,withIntermediateDirectories:false,
                                                        attributes:[.posixPermissions:0o700])
            } catch {
                fail("The verification directory must be new and writable.")
                return
            }
            var env = ProcessInfo.processInfo.environment
            env["LOCALAPPDATA"] = root
            child.environment = env
        }
        child.standardInput = input
        child.standardOutput = output
        child.standardError = FileHandle.nullDevice
        child.terminationHandler = { [weak self] _ in
            DispatchQueue.main.async {
                self?.fail("The local service stopped. Verify Python 3.11 or newer and access to Application Support.")
            }
        }
        process = child
        control = input
        do { try child.run() }
        catch { fail("Unable to start the local service."); return }
        DispatchQueue.global(qos:.userInitiated).async { [weak self] in
            let bytes = output.fileHandleForReading.availableData
            let value = String(decoding: bytes, as: UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
            DispatchQueue.main.async {
                guard let self = self, !self.closing else { return }
                guard let url = URL(string:value), url.scheme=="http", url.host=="127.0.0.1",
                      url.port != nil, url.path=="/" else {
                    self.fail("Unable to reach the local service.")
                    return
                }
                self.address = url
                self.web.load(URLRequest(url:url))
            }
        }
        DispatchQueue.main.asyncAfter(deadline:.now()+15) { [weak self] in
            if self?.address == nil { self?.fail("The local service did not start within 15 seconds.") }
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard verifying, !checkStarted, webView.url == address else { return }
        checkStarted = true
        let check = """
        const ready = async selector => {
            for (let i=0; i<150; i++) {
                const el=document.querySelector(selector);
                if (el && !document.body.hasAttribute('aria-busy')) return el;
                await new Promise(done=>setTimeout(done,100));
            }
            throw Error('Timed out waiting for an application control');
        };
        (await ready('#demo')).click();
        (await ready('dialog[open] #confirm')).click();
        await ready('#weekly');
        if(document.documentElement.lang !== 'en')return false;
        (await ready('#lang')).click();
        const title=await ready('main h1');
        if (title.textContent!=='موجزك'||document.documentElement.dir!=='rtl')return false;
        (await ready('main .focus [data-id="P1-10"]')).click();
        const source=await ready('dialog[open] a.original');
        return source.hostname==='studio0.example' && document.querySelectorAll('#side nav button').length===8;
        """
        webView.callAsyncJavaScript(check,arguments:[:],in:nil,in:.page) { [weak self] outcome in
            guard let self = self, !self.closing else { return }
            if case .success(let value) = outcome, (value as? Bool) == true {
                print("PASS Flowstack WKWebView profile, English, Arabic, navigation and evidence")
                NSApp.terminate(nil)
            } else {
                self.fail("The installed WKWebView did not complete the bilingual evidence journey.")
            }
        }
    }

    private func fail(_ reason:String) {
        guard !closing else { return }
        closing = true
        if verifying {
            print("FAIL " + reason)
            NSApp.terminate(nil)
            return
        }
        let alert = NSAlert()
        alert.messageText = "Flowstack"
        alert.informativeText = reason
        alert.runModal()
        NSApp.terminate(nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        closing = true
        control?.fileHandleForWriting.closeFile()
        if let child = process, child.isRunning {
            for _ in 0..<20 {
                if !child.isRunning { break }
                Thread.sleep(forTimeInterval:0.05)
            }
            if child.isRunning { child.terminate() }
        }
    }

    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction,
                 decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url, let origin = address else {
            decisionHandler(.cancel); return
        }
        let local = url.scheme==origin.scheme && url.host==origin.host && url.port==origin.port
        let blob = url.absoluteString.hasPrefix("blob:"+origin.absoluteString)
        if action.shouldPerformDownload && (local || blob) { decisionHandler(.download) }
        else { decisionHandler(local ? .allow : .cancel) }
    }

    func webView(_ webView:WKWebView, decidePolicyFor response:WKNavigationResponse,
                 decisionHandler:@escaping (WKNavigationResponsePolicy)->Void) {
        let header = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField:"Content-Disposition") ?? ""
        decisionHandler(header.lowercased().contains("attachment") ? .download : .allow)
    }

    func webView(_ webView:WKWebView, navigationAction:WKNavigationAction, didBecome download:WKDownload) {
        download.delegate = self
    }

    func webView(_ webView:WKWebView, navigationResponse:WKNavigationResponse, didBecome download:WKDownload) {
        download.delegate = self
    }

    func download(_ download:WKDownload, decideDestinationUsing response:URLResponse, suggestedFilename:String,
                  completionHandler:@escaping (URL?)->Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.beginSheetModal(for:window) { result in
            if result == .OK, let destination = panel.url,
               !FileManager.default.fileExists(atPath:destination.path) {
                completionHandler(destination)
            } else {
                completionHandler(nil)
            }
        }
    }

    func webView(_ webView:WKWebView, runOpenPanelWith parameters:WKOpenPanelParameters,
                 initiatedByFrame frame:WKFrameInfo, completionHandler:@escaping ([URL]?)->Void) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.beginSheetModal(for:window) { result in completionHandler(result == .OK ? panel.urls : nil) }
    }

    func webView(_ webView:WKWebView, runJavaScriptConfirmPanelWithMessage message:String,
                 initiatedByFrame frame:WKFrameInfo, completionHandler:@escaping (Bool)->Void) {
        let panel = NSAlert()
        panel.messageText = message
        panel.addButton(withTitle:"OK")
        panel.addButton(withTitle:"Cancel")
        panel.beginSheetModal(for:window) { result in completionHandler(result == .alertFirstButtonReturn) }
    }

    func webView(_ webView:WKWebView, runJavaScriptAlertPanelWithMessage message:String,
                 initiatedByFrame frame:WKFrameInfo, completionHandler:@escaping ()->Void) {
        let panel = NSAlert()
        panel.messageText = message
        panel.beginSheetModal(for:window) { _ in completionHandler() }
    }
}

let app = NSApplication.shared
let delegate = Host()
app.setActivationPolicy(.regular)
app.delegate = delegate
app.run()
