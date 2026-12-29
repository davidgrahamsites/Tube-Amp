import SwiftUI
import AppKit
import Observation

@MainActor
final class RunGuard: NSObject, NSApplicationDelegate {
    static var job: Task<Void, Never>?
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let job = Self.job else { return .terminateNow }
        job.cancel()
        return .terminateCancel
    }
}

@MainActor @Observable
final class RunDisplay {
    var running = false
    var completed = 0
    var status = ""
    var failed = false
    var folder: URL?
    var trace: WaveTrace?
    var meter: SupplyReading?

    func receive(_ update: RunUpdate) {
        switch update {
        case .stage(let value): if running { status = value }
        case .trace(let value): trace = value
        case .meter(let value): meter = value
        case .progress(let value): completed = value
        }
    }

    func begin(_ plan: RunPlan, feed: LiveFeed, instruments: InstrumentState) {
        guard !running, RunGuard.job == nil else { return }
        let sourceConnected = instruments.rigol.sample != nil
        let supplyConnected = instruments.instek.sample != nil
        let scopeConnected = feed.identity != nil
        let originalMode = feed.mode
        let live = feed.live
        let port = instruments.port
        running = true
        failed = false
        trace = nil
        meter = nil
        completed = 0
        folder = nil
        status = "Reserving USB…"
        RunGuard.job = Task {
            defer { running = false; RunGuard.job = nil }
            if plan.scopeChannel != nil { await feed.disconnect() }
            if plan.usesRigol { await instruments.rigol.release() }
            if plan.usesInstek { await instruments.instek.release() }
            do {
                try Task.checkCancellation()
                let parent = URL.documentsDirectory.appendingPathComponent("Scope Link Runs")
                try FileManager.default.createDirectory(at: parent, withIntermediateDirectories: true)
                let name = Date.now.ISO8601Format().replacingOccurrences(of: ":", with: "-")
                let destination = parent.appendingPathComponent(name + "-" + String(UUID().uuidString.prefix(6)))
                let runner = AutomatedRun(report: { [weak self] update in
                    Task { @MainActor in self?.receive(update) }
                })
                folder = destination
                try await runner.execute(plan, port: port, folder: destination)
                status = plan.active ? "Complete. Requested outputs confirmed OFF." : "Complete. Read only."
                completed = plan.total
            } catch {
                status = error is CancellationError ? "Stopped." : error.localizedDescription
                failed = true
                if let folder, !FileManager.default.fileExists(atPath: folder.path) { self.folder = nil }
            }
            // Restore monitoring only. Never replay a configuration or an ON command.
            if sourceConnected && plan.usesRigol && !failed {
                instruments.rigol.run { try await $0.connect { try Rigol(RigolPort()) } }
            }
            if supplyConnected && plan.usesInstek && !failed {
                instruments.instek.run { try await $0.connect { try Instek(InstekPort(path: port, resumeLocal: false)) } }
            }
            if scopeConnected && plan.scopeChannel != nil {
                Task {
                    await feed.connect()
                    feed.select(originalMode)
                    if live { feed.start() }
                }
            }
        }
    }
}

struct RunSheet: View {
    @Environment(\.dismiss) private var dismiss
    let instruments: InstrumentState
    let feed: LiveFeed
    @State private var display = RunDisplay()
    @State private var enableScope = true
    @State private var scopeCH = BenchChannel.one
    @State private var source = 0
    @State private var power = 0
    @State private var sourceCH = BenchChannel.one
    @State private var wave = RigolWave.sine
    @State private var hz = "1000"
    @State private var amplitude = ""
    @State private var highZ = true
    @State private var volts = ["", ""]
    @State private var amps = ["", ""]
    @State private var fixed = false
    @State private var count = "3"
    @State private var delay = "500"
    @State private var settle = "250"
    @State private var review = false

    private var plan: RunPlan {
        let points = hz.split(separator: ",", omittingEmptySubsequences: false)
            .map { Double($0.trimmingCharacters(in: .whitespaces)) ?? .nan }
        let tone = SignalPlan(channel: sourceCH, wave: wave, frequenciesHz: points,
                              vpp: Double(amplitude) ?? .nan, highZ: highZ)
        let rails = [0,1].map { RailSettings(volts: Double(volts[$0]) ?? .nan, amps: Double(amps[$0]) ?? .nan) }
        return RunPlan(signal: source == 2 ? tone : nil,
                       supply: power == 2 ? PowerPlan(ch1: rails[0], ch2: rails[1], includeFixedCH3: fixed) : nil,
                       scopeChannel: enableScope ? scopeCH : nil, readingsPerStep: Int(count) ?? 0,
                       settleMS: Int(settle) ?? -1, intervalMS: Int(delay) ?? -1,
                       monitorRigol: source == 1, monitorInstek: power == 1)
    }
    private var problem: String? {
        if plan.usesInstek && instruments.port.isEmpty { return "Select the Instek port on the instrument panel." }
        do { try plan.validate(); return nil } catch { return error.localizedDescription }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Label("Automated test", systemImage: "waveform.path.ecg").font(.title2.bold())
                Spacer()
                if !display.running { Button("Done") { dismiss() }.keyboardShortcut(.cancelAction) }
            }
            Divider()
            if display.running || !display.status.isEmpty { results } else { editor }
            Divider()
            HStack {
                if display.running {
                    Text("Stop requests OFF for each output started by this run.").font(.caption)
                    Spacer()
                    Button("Stop test", role: .destructive) {
                        display.status = "Stopping…"
                        RunGuard.job?.cancel()
                    }.buttonStyle(.borderedProminent).tint(.red)
                } else if !display.status.isEmpty {
                    Button("Edit test") { display = RunDisplay() }
                    Spacer()
                    if let folder = display.folder {
                        Button("Show record") { NSWorkspace.shared.open(folder) }
                        Button("Copy log") {
                            if let text = try? String(contentsOf: folder.appendingPathComponent("readings.jsonl"), encoding: .utf8) {
                                NSPasteboard.general.clearContents()
                                NSPasteboard.general.setString(text, forType: .string)
                            }
                        }
                    }
                } else {
                    Text(problem ?? (plan.active ? "Outputs switch off at the end of the test." : "Read only. Outputs stay as set."))
                        .font(.callout).foregroundStyle(problem == nil ? Color.secondary : Color.orange)
                    Spacer()
                    Button(plan.active ? "Review test…" : "Run test") {
                        if plan.active { review = true } else { display.begin(plan, feed: feed, instruments: instruments) }
                    }.buttonStyle(.borderedProminent).disabled(problem != nil || feed.panelBusy || instruments.instek.busy || instruments.rigol.busy)
                }
            }
        }.padding(22).frame(width: 590, height: 522)
        .interactiveDismissDisabled(display.running)
        .onAppear {
            source = instruments.rigol.sample == nil ? 0 : 1
            power = instruments.instek.sample == nil ? 0 : 1
            enableScope = feed.identity != nil || (power == 0 && source == 0)
            scopeCH = feed.mode == .ch2 ? .two : .one
        }
        .onDisappear { if display.running { RunGuard.job?.cancel() } }
        .alert("Start the test and enable outputs?", isPresented: $review) {
            Button("Cancel", role: .cancel) {}
            Button("Start test") { display.begin(plan, feed: feed, instruments: instruments) }
        } message: { Text(plan.summary + "\nCheck the load and wiring first. Loss of USB or Mac power can leave an output on.") }
    }

    private func mode(_ title: String, _ value: Binding<Int>) -> some View {
        HStack {
            Text(title).fontWeight(.medium)
            Spacer()
            Picker(title, selection: value) {
                Text("Skip").tag(0); Text("Monitor").tag(1); Text("Drive").tag(2)
            }.pickerStyle(.segmented).labelsHidden().frame(width: 260)
        }
    }
    private func field(_ label: String, _ text: Binding<String>, width: CGFloat = 62) -> some View {
        HStack(spacing: 4) {
            TextField(label, text: text).frame(width: width).textFieldStyle(.roundedBorder)
            Text(label).foregroundStyle(.secondary)
        }
    }

    private var editor: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Toggle("Capture Siglent traces", isOn: $enableScope)
                    Spacer()
                    Picker("Scope", selection: $scopeCH) {
                        Text("CH1").tag(BenchChannel.one); Text("CH2").tag(BenchChannel.two)
                    }.labelsHidden().pickerStyle(.segmented).frame(width: 135).disabled(!enableScope)
                }
                Divider()
                mode("Rigol DG1022", $source)
                if source == 2 {
                    HStack {
                        Picker("Channel", selection: $sourceCH) {
                            Text("CH1").tag(BenchChannel.one); Text("CH2").tag(BenchChannel.two)
                        }.labelsHidden().frame(width: 88)
                        Picker("Wave", selection: $wave) {
                            ForEach(RigolWave.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                        }.labelsHidden().frame(width: 93)
                        Picker("Load", selection: $highZ) {
                            Text("High Z").tag(true); Text("50 Ω").tag(false)
                        }.labelsHidden().frame(width: 104)
                        field("Vpp", $amplitude)
                    }
                    HStack {
                        Text("Steps in Hz")
                        TextField("100, 1000, 10000", text: $hz).textFieldStyle(.roundedBorder)
                    }
                    Text("Separate frequencies with commas. Offset is 0 V.").font(.caption).foregroundStyle(.secondary)
                }
                Divider()
                mode("GW Instek GPD-3303S", $power)
                if power == 2 {
                    ForEach(0..<2, id: \.self) { i in
                        HStack {
                            Text("CH\(i + 1)").frame(width: 55)
                            field("V", $volts[i], width: 90)
                            field("A limit", $amps[i], width: 90)
                        }
                    }
                    Toggle("Include fixed CH3 at its front panel setting", isOn: $fixed)
                }
                Divider()
                Text("Timing per step").font(.headline)
                HStack {
                    field("readings", $count)
                    field("ms to settle", $settle)
                    field("ms pause", $delay)
                }
                Text("Monitor records readings. Drive sets and switches outputs. The pause starts after each reading. Records go to Documents › Scope Link Runs.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }.padding(.trailing, 10)
        }
    }

    private var results: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(display.status).font(.headline).foregroundStyle(display.failed ? Color.orange : Color.primary).textSelection(.enabled)
            ProgressView(value: Double(display.completed), total: Double(max(1, plan.total)))
            Text("\(display.completed) of \(plan.total) readings").monospacedDigit()
            if let trace = display.trace {
                TraceDisplay(trace: trace).frame(maxHeight: 200)
            }
            if let meter = display.meter {
                Text("Last Instek sample · \(meter.output)").font(.caption.bold())
                HStack {
                    ForEach(meter.rails, id: \.channel) { rail in
                        Text(String(format: "CH%d  %.3f V  %.3f A", rail.channel, rail.measuredV, rail.measuredA))
                    }
                }.font(.system(.callout, design: .monospaced))
            }
            Spacer()
        }
    }
}
