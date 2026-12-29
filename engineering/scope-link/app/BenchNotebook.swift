import AppKit
import Observation

@MainActor @Observable
final class BenchNotebook {
    var step: BenchStep = .windings
    var showGuide = true
    var notice = ""
    var issue = ""
    private let store: BenchStore
    private var readable = true
    var run: BenchRun {
        didSet {
            notice = ""
            guard readable else { return }
            do {
                try store.write(run)
                issue = ""
            } catch {
                issue = "Draft unsaved. \(error.localizedDescription)"
            }
        }
    }

    init(store: BenchStore = .local) {
        self.store = store
        do { run = try store.read() }
        catch {
            run = BenchRun()
            readable = false
            issue = "Existing draft unreadable. Autosave is off. Export your work."
        }
    }

    func attach(_ feed: LiveFeed) {
        guard run.mayRecord(step), let frame = BenchCapture.take(from: feed) else {
            notice = "Wait for a fresh Screen or Fast CH1 frame."
            return
        }
        run.frames[step.key] = frame
    }

    func copy() {
        let board = NSPasteboard.general
        board.clearContents()
        notice = board.setString(run.report(), forType: .string) ? "Readings copied." : "Copy failed."
    }

    func save() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.canCreateDirectories = true
        panel.allowsMultipleSelection = false
        panel.prompt = "Save Record Here"
        panel.message = "Choose a folder for the dated test record and any attached frames."
        guard panel.runModal() == .OK, let parent = panel.url else { return }
        do {
            let folder = try BenchStore.export(run, to: parent)
            notice = "Saved \(folder.lastPathComponent)"
        } catch {
            notice = "Save failed. \(error.localizedDescription)"
        }
    }
}
