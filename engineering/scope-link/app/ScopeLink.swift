import AppKit
import Observation
import SwiftUI
import UniformTypeIdentifiers

@main
enum ScopeLinkEntry {
    @MainActor static func main() async {
        let args = CommandLine.arguments.dropFirst()
        if args.first == "bench" { exit(await BenchCommand.run(Array(args.dropFirst()))) }
        ScopeLinkApp.main()
    }
}

struct ScopeLinkApp: App {
    @NSApplicationDelegateAdaptor(RunGuard.self) private var runGuard
    var body: some Scene {
        Window("Scope Link", id: "scope-link") {
            ScopeWindow()
                .frame(minWidth: 980, minHeight: 560)
        }
        .defaultSize(width: 1120, height: 720)
        .commands { SweepCommands() }
    }
}

@MainActor
private extension LiveFeed {
    func saveTrace() {
        guard let trace else { return }
        let dialog = NSSavePanel()
        dialog.nameFieldStringValue = "CH\(trace.scale.channel) samples.csv"
        dialog.allowedContentTypes = [.commaSeparatedText]
        guard dialog.runModal() == .OK, let url = dialog.url else { return }
        do {
            try trace.csv.write(to: url, atomically: true, encoding: .utf8)
        } catch {
            commandWarning = "Could not save trace. \(error.localizedDescription)"
        }
    }

    func copyTrace() {
        guard let trace else { return }
        NSPasteboard.general.clearContents()
        if !NSPasteboard.general.setString(trace.csv, forType: .string) {
            commandWarning = "Could not copy trace."
        }
    }

    func save() {
        guard let capture else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "Scope Capture.\(capture.fileExtension)"
        panel.allowedContentTypes = [UTType(filenameExtension: capture.fileExtension) ?? .image]
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do {
            try capture.bytes.write(to: url, options: .atomic)
        } catch {
            commandWarning = "Could not save the image. \(error.localizedDescription)"
        }
    }

    func copyImage() {
        guard let capture, let image = NSImage(data: capture.bytes) else { return }
        let clipboard = NSPasteboard.general
        clipboard.clearContents()
        if clipboard.writeObjects([image]) {
            status = "Scope image copied."
        } else {
            commandWarning = "Could not copy the scope image."
        }
    }
}

struct ScopeWindow: View {
    @State private var state = LiveFeed()
    @State private var generator = GeneratorState()
    @State private var sidebar: Sidebar? = .instruments
    @State private var book = BenchNotebook()
    @State private var instruments = InstrumentState()
    @State private var showingSweep = false
    private enum Sidebar { case panel, generator, tests, instruments }

    private var guiding: Bool { sidebar == .tests && (book.showGuide || state.identity == nil) }

    var body: some View {
        VStack(alignment: .leading, spacing: 15) {
            HStack(alignment: .center) {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Scope Link")
                        .font(.system(size: 25, weight: .semibold))
                    Text(state.identity?.label ?? "Siglent oscilloscope · USB")
                        .font(.system(.caption, design: .monospaced))
                        .foregroundStyle(.secondary)
                        .textSelection(.enabled)
                }
                Spacer()
                Button("Tests", systemImage: "list.clipboard") {
                    sidebar = sidebar == .tests ? nil : .tests
                    if sidebar == .tests { book.showGuide = !state.live }
                }
                .keyboardShortcut("t", modifiers: [.command, .shift])
                .foregroundStyle(sidebar == .tests ? Color.accentColor : Color.primary)
                .disabled(generator.running)
                .help(generator.running ? "Stop the Mac generator before opening Tests." : "Open Renegade bench tests")
                Button("Panel", systemImage: "switch.2") {
                    sidebar = sidebar == .panel ? nil : .panel
                }
                .foregroundStyle(sidebar == .panel ? Color.accentColor : Color.primary)
                Button("Instruments", systemImage: "slider.horizontal.3") {
                    sidebar = sidebar == .instruments ? nil : .instruments
                }
                .foregroundStyle(sidebar == .instruments ? Color.accentColor : Color.primary)
                Button(generator.running ? "Mac Audio On" : "Mac Audio", systemImage: "waveform") {
                    sidebar = sidebar == .generator ? nil : .generator
                }
                .foregroundStyle(generator.running ? Color.orange : (sidebar == .generator ? Color.accentColor : Color.primary))
                Button("Scan USB", systemImage: "cable.connector") {
                    Task { await state.scan() }
                }
                .disabled(state.busy || state.live)
                if state.identity == nil {
                    Button("Connect scope", systemImage: "link") {
                        Task { await state.connect(); state.start() }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(state.busy)
                } else {
                    Button("Disconnect scope") {
                        Task { await state.disconnect() }
                    }
                    .disabled(state.busy)
                }
            }

            HStack(alignment: .top, spacing: 14) {
                VStack(spacing: 10) {
                    if sidebar == .tests && state.identity != nil {
                        Picker("Test view", selection: $book.showGuide) {
                            Text("Wiring & readings").tag(true)
                            Text("Scope").tag(false)
                        }.pickerStyle(.segmented).labelsHidden()
                    }
                    if !guiding && state.identity?.hasPanel == true {
                        HStack(spacing: 9) {
                            Picker("Display", selection: Binding(get: { state.mode }, set: { state.select($0) })) {
                                ForEach(ViewMode.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                            }
                            .labelsHidden()
                            .pickerStyle(.segmented)
                            .disabled(state.panelBusy)
                            if state.mode != .screen {
                                Button(state.capture == nil ? "View menu" : "Refresh menu",
                                       systemImage: state.capture == nil ? "sidebar.right" : "arrow.clockwise") {
                                    state.showMenu()
                                }
                                .disabled(!state.canPress)
                                .help("Read this scope menu once without pressing a physical button")
                            }
                        }
                    }
                    Group {
                        if guiding {
                            BenchGuide(book: book)
                        } else if let trace = state.trace {
                            HStack(spacing: 7) {
                                TraceDisplay(trace: trace)
                                if let capture = state.capture {
                                    FastMenu(feed: state, capture: capture)
                                }
                            }
                        } else {
                            ScopeDisplay(feed: state)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .overlay { if !guiding { FrameWarning(feed: state) } }
                }
                if sidebar == .tests {
                    BenchPanel(book: book, feed: state)
                } else if sidebar == .instruments {
                    InstrumentsPanel(instruments: instruments, feed: state, audioRunning: generator.running, showSweep: $showingSweep)
                } else if sidebar == .generator {
                    GeneratorPanel(generator: generator)
                } else if sidebar == .panel {
                    ScopePanel(feed: state)
                }
            }

            if !guiding || state.identity != nil {
                connectionBar
            }
            statusBar
        }
        .padding(22)
        .task(id: state.generation) {
            if state.live { await state.monitor() }
        }
        .task(id: instruments.rigol.sample != nil) {
            await instruments.rigol.monitor(delay: .seconds(4))
        }
        .task(id: instruments.instek.sample != nil) {
            await instruments.instek.monitor(delay: .milliseconds(250))
        }
        .task(id: generator.running) {
            if generator.running { await generator.watchRoute() }
        }
        .onDisappear {
            generator.abort()
            instruments.rigol.close()
            instruments.instek.close()
            state.stop()
            Task {
                while state.busy { try? await Task.sleep(for: .milliseconds(50)) }
                await state.disconnect()
            }
        }
        .focusedSceneValue(\.audioSweepAction, SweepAction(enabled: !generator.running && !state.panelBusy &&
                           !instruments.rigol.busy && !showingSweep && !state.showsReport) { showingSweep = true })
        .sheet(isPresented: $showingSweep) {
            SweepSheet(feed: state, instruments: instruments)
        }
        .sheet(isPresented: $state.showsReport) { usbReport }
    }

    private var connectionBar: some View {
        HStack(spacing: 12) {
            Button(state.live ? "Stop Live" : "Start Live",
                   systemImage: state.live ? "stop.fill" : "play.fill") {
                if state.live { state.stop() } else {
                    if sidebar == .tests { book.showGuide = false }
                    state.start()
                }
            }
            .disabled(state.identity == nil || state.busy)
            if state.mode == .screen {
                Button("Copy Image", systemImage: "document.on.document") { state.copyImage() }
                    .disabled(state.capture == nil)
                Button("Save Image…", systemImage: "square.and.arrow.down") { state.save() }
                    .disabled(state.capture == nil)
            } else {
                Button("Copy CSV", systemImage: "document.on.document") { state.copyTrace() }
                    .disabled(state.trace == nil)
                Button("Save CSV…", systemImage: "square.and.arrow.down") { state.saveTrace() }
                    .disabled(state.trace == nil)
            }
            Spacer()
            FeedBadge(feed: state)
        }

    }

    private var statusBar: some View {
        HStack {
            if guiding && !state.live {
                Text("Bench guide   ·   Manual entry   ·   One local draft")
            } else if state.retry > 0 {
                Text("Retry \(state.retry) · \(state.status)").foregroundStyle(.orange)
            } else if !state.status.isEmpty {
                Text(state.status)
            } else if let date = state.receivedDate {
                Text("Updated \(date.formatted(date: .omitted, time: .standard))  ·  Frame \(state.frameNumber)")
                    .monospacedDigit()
            }
            Spacer()
            if let message = state.commandWarning {
                Text(message).foregroundStyle(.orange)
                Button("Dismiss", systemImage: "xmark.circle") { state.commandWarning = nil }
                    .labelStyle(.iconOnly).buttonStyle(.plain)
            } else if state.identity?.hasPanel == true && state.live {
                if let preview = state.menuPreview {
                    Text("\(preview.name) preview · check the menu, then press again.")
                        .foregroundStyle(.cyan)
                } else if state.mode != .screen && state.capture == nil {
                    Text("View menu to use F1–F5 beside the trace.")
                } else if state.mode != .screen {
                    Text("Select a row. Refresh after using the scope by hand.")
                } else {
                    Text("F1–F5 select menu rows. Menu shows or hides them.")
                }
            }
        }
        .font(.callout)
        .foregroundStyle(.secondary)
        .frame(minHeight: 24, alignment: .leading)
    }

    private var usbReport: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("USB devices").font(.headline)
            Text(state.status).foregroundStyle(.secondary)
            ScrollView {
                Text(state.report)
                    .font(.system(.callout, design: .monospaced))
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack {
                Button("Copy Report") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(state.report, forType: .string)
                }
                Spacer()
                Button("Done") { state.showsReport = false }
                    .keyboardShortcut(.defaultAction)
            }
        }
        .frame(width: 490, height: 300)
        .padding(20)
    }
}

struct ScopeDisplay: View {
    let feed: LiveFeed
    private var connected: Bool { feed.identity != nil }
    private var live: Bool { feed.live }

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(red: 0.028, green: 0.064, blue: 0.09))
            if let capture = feed.capture, let image = NSImage(data: capture.bytes) {
                let showKeys = feed.identity?.hasPanel == true && capture.menuPixels != nil
                Image(nsImage: image)
                    .interpolation(.none)
                    .resizable()
                    .scaledToFit()
                    .accessibilityLabel("Oscilloscope screen")
                    .padding(.trailing, showKeys ? 46 : 0)
                    .overlay {
                        if showKeys { ScreenKeys(feed: feed) }
                    }
                    .padding(12)
            } else if live {
                ProgressView("Reading the scope display…")
                    .colorScheme(.dark)
            } else {
                Canvas { context, size in
                    var lines = Path()
                    let inset = 24.0
                    for cell in 0...10 {
                        let x = inset + (size.width - 2 * inset) * Double(cell) / 10
                        lines.move(to: CGPoint(x: x, y: inset))
                        lines.addLine(to: CGPoint(x: x, y: size.height - inset))
                    }
                    for cell in 0...8 {
                        let y = inset + (size.height - 2 * inset) * Double(cell) / 8
                        lines.move(to: CGPoint(x: inset, y: y))
                        lines.addLine(to: CGPoint(x: size.width - inset, y: y))
                    }
                    context.stroke(lines, with: .color(.mint.opacity(0.12)), lineWidth: 1)
                }.accessibilityHidden(true)
                VStack(spacing: 9) {
                    Image(systemName: "waveform.path").font(.system(size: 32))
                        .foregroundStyle(.mint)
                    Text(connected ? "Ready for live capture" : "No scope connected")
                        .font(.headline)
                        .foregroundStyle(.white)
                    Text(connected ? "Select Start Live." : "Set Back USB to Computer on the oscilloscope.")
                        .font(.callout)
                        .foregroundStyle(.white.opacity(0.66))
                }
                .padding(18)
                .background(RoundedRectangle(cornerRadius: 10).fill(Color(red: 0.028, green: 0.064, blue: 0.09)))
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
