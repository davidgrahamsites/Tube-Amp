import SwiftUI
import Observation

@MainActor @Observable
final class DeviceCard<Driver, Snapshot: Sendable> {
    let device: BenchDevice<Driver, Snapshot>
    private(set) var sample: Snapshot?
    private(set) var error = ""
    private(set) var busy = false
    private(set) var receipt: Date?
    init(_ device: BenchDevice<Driver, Snapshot>) { self.device = device }

    func run(_ operation: @escaping @MainActor (BenchDevice<Driver, Snapshot>) async throws -> Snapshot?) {
        guard !busy else { return }
        busy = true
        error = ""
        Task {
            defer { busy = false }
            do {
                sample = try await operation(device)
                receipt = sample == nil ? nil : .now
            } catch {
                sample = nil
                receipt = nil
                self.error = error.localizedDescription + " Check the panel before reconnecting."
            }
        }
    }
    func monitor(delay: Duration) async {
        while sample != nil, !Task.isCancelled {
            do {
                try await Task.sleep(for: delay)
                guard !busy, sample != nil else { continue }
                let update = try await device.perform()
                guard !Task.isCancelled, !busy, sample != nil else { continue }
                sample = update
                receipt = .now
            } catch {
                guard !Task.isCancelled, !busy else { return }
                sample = nil
                receipt = nil
                self.error = error.localizedDescription + " Connection lost. Check the panel."
                return
            }
        }
    }

    func release() async {
        busy = true
        sample = nil
        receipt = nil
        await device.disconnect()
        busy = false
    }
    func close() { run { await $0.disconnect(); return nil } }
}

@MainActor @Observable
final class InstrumentState {
    let rigol = DeviceCard(RigolSession { try $0.read() })
    let instek = DeviceCard(InstekSession { try $0.read() })
    var ports: [String] = []
    var port = ""
    func refresh() {
        ports = InstekPort.available
        if !ports.contains(port) { port = ports.count == 1 ? ports[0] : "" }
    }
}

struct InstrumentsPanel: View {
    @Bindable var instruments: InstrumentState
    let feed: LiveFeed
    let audioRunning: Bool
    @Binding var showSweep: Bool
    @State private var showRun = false
    @State private var generatorChannel = BenchChannel.one
    @State private var supplyChannel = BenchChannel.one
    @State private var hz = "1000"
    @State private var vpp = "0.2"
    @State private var wave = RigolWave.sine
    @State private var highZ = true
    @State private var volts = ""
    @State private var amps = ""
    @State private var confirmSupply = false
    private var rigol: DeviceCard<Rigol, [GeneratorReading]> { instruments.rigol }
    private var instek: DeviceCard<Instek, SupplyReading> { instruments.instek }

    var body: some View {
        VStack(alignment: .leading, spacing: 9) {
            HStack {
                Text("Bench instruments").font(.headline)
                Spacer()
                Button("Refresh ports", systemImage: "arrow.clockwise") { instruments.refresh() }
                    .labelStyle(.iconOnly).disabled(instek.busy || instek.sample != nil)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    GroupBox {
                        VStack(alignment: .leading, spacing: 9) {
                            details(rigol)
                            if let samples = rigol.sample {
                                forRigol(samples)
                            } else {
                                Text("Rear USB Device  ·  USBTMC").foregroundStyle(.secondary)
                                Button("Connect Rigol") { rigol.run { try await $0.connect { try Rigol(RigolPort()) } } }
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).disabled(rigol.busy).padding(6)
                    } label: { Label("Rigol DG1022", systemImage: "waveform.path") }
                    GroupBox {
                        VStack(alignment: .leading, spacing: 9) {
                            details(instek)
                            if let sample = instek.sample {
                                forInstek(sample)
                            } else {
                                Text("Rear USB  ·  9600 baud").foregroundStyle(.secondary)
                                Picker("Port", selection: $instruments.port) {
                                    Text(instruments.ports.isEmpty ? "No USB serial port" : "Select a port").tag("")
                                    ForEach(instruments.ports, id: \.self) { Text($0).tag($0) }
                                }.labelsHidden()
                                Button("Connect Instek") {
                                    let path = instruments.port
                                    instek.run { try await $0.connect { try Instek(InstekPort(path: path)) } }
                                }.disabled(instruments.port.isEmpty)
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).disabled(instek.busy).padding(6)
                    } label: { Label("GW Instek GPD-3303S", systemImage: "bolt.horizontal") }
                    Text("Readings refresh automatically. Disconnect leaves outputs as set.")
                        .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }.padding(.trailing, 5)
            }
            Divider()
            Button { showSweep = true } label: {
                Label("Audio sweep · 20 Hz–20 kHz…", systemImage: "chart.xyaxis.line")
                    .frame(maxWidth: .infinity)
            }
            .controlSize(.large)
            .disabled(audioRunning || rigol.busy || feed.panelBusy)
            .help("Run one or more direct CH1 sweeps. Compare saved results.")
            Button { showRun = true } label: {
                Label("Automated test…", systemImage: "play.rectangle").frame(maxWidth: .infinity)
            }
            .controlSize(.large).buttonStyle(.borderedProminent)
            .disabled(audioRunning || instek.busy || rigol.busy || feed.panelBusy)
            .help(audioRunning ? "Stop Mac Audio before testing." : "Set a sequence, capture readings and switch outputs off.")
            .sheet(isPresented: $showRun) {
                RunSheet(instruments: instruments, feed: feed)
            }
        }.font(.callout).controlSize(.small).frame(width: 340).onAppear {
            if instek.sample == nil { instruments.refresh() }
        }
    }

    @ViewBuilder private func details<D, S>(_ card: DeviceCard<D, S>) -> some View {
        if card.busy {
            HStack { ProgressView().controlSize(.small); Text("Waiting for instrument…") }
        } else if !card.error.isEmpty {
            Text(card.error).foregroundStyle(.orange).fixedSize(horizontal: false, vertical: true)
        } else if let time = card.receipt {
            HStack {
                Image(systemName: "arrow.triangle.2.circlepath").foregroundStyle(Color.accentColor)
                Text(time.formatted(date: .omitted, time: .standard)).monospacedDigit().foregroundStyle(.secondary)
                Spacer()
                Button("Disconnect") { card.close() }
            }
        }
    }

    private func select(_ selection: Binding<BenchChannel>) -> some View {
        Picker("Channel", selection: selection) {
            ForEach(BenchChannel.allCases, id: \.self) { Text($0.label).tag($0) }
        }.pickerStyle(.segmented).labelsHidden()
    }

    private func field(_ unit: String, _ value: Binding<String>) -> some View {
        HStack(spacing: 4) {
            TextField(unit, text: value).textFieldStyle(.roundedBorder).monospacedDigit()
            Text(unit).foregroundStyle(.secondary)
        }
    }

    @ViewBuilder private func forRigol(_ samples: [GeneratorReading]) -> some View {
        let selected = generatorChannel
        let actual = samples[selected.rawValue - 1]
        let settings = ToneSettings(wave: wave, hz: Double(hz) ?? .nan, vpp: Double(vpp) ?? .nan, highZ: highZ)
        select($generatorChannel)
        HStack {
            Text("\(actual.waveform)  \(actual.frequencyHz.formatted()) Hz").bold()
            Spacer()
            Text(actual.outputOn ? "ON" : "OFF").foregroundStyle(actual.outputOn ? Color.orange : Color.secondary)
            Button("Output off") { rigol.run { try await $0.perform { try $0.off(selected) } } }
        }
        Text("\(actual.amplitude.formatted()) \(actual.unit)  ·  \(actual.offsetV.formatted()) V offset  ·  \(actual.loadOhms == "High Z" ? "High Z" : actual.loadOhms + " Ω")").monospacedDigit()
        Divider()
        Text("New settings  ·  0 V offset").foregroundStyle(.secondary)
        HStack {
            Picker("Wave", selection: $wave) {
                ForEach(RigolWave.allCases, id: \.self) { Text($0.rawValue).tag($0) }
            }.labelsHidden()
            Picker("Load", selection: $highZ) { Text("High Z").tag(true); Text("50 Ω").tag(false) }.labelsHidden()
        }
        HStack { field("Hz", $hz); field("Vpp", $vpp) }
        if !settings.valid { Text("Use 1–100000 Hz and 0.02–3 Vpp.").foregroundStyle(.secondary) }
        Button("Apply \(selected.label) with output off") {
            rigol.run { try await $0.perform { try $0.apply(settings, to: selected) } }
        }.disabled(!settings.valid || actual.outputOn)
    }

    @ViewBuilder private func forInstek(_ sample: SupplyReading) -> some View {
        let selected = supplyChannel
        let settings = RailSettings(volts: Double(volts) ?? .nan, amps: Double(amps) ?? .nan)
        HStack {
            Text("\(sample.tracking)  ·  \(sample.output)").bold()
            Spacer()
            Button("All outputs off") { instek.run { try await $0.perform { try $0.off() } } }
        }
        Grid(alignment: .leading, horizontalSpacing: 10, verticalSpacing: 5) {
            GridRow { Text(""); Text("Set V / limit A"); Text("Meter V / A") }.foregroundStyle(.secondary)
            ForEach(sample.rails, id: \.channel) { r in
                GridRow {
                    Text("CH\(r.channel)")
                    Text(String(format: "%.3f / %.3f", r.setV, r.limitA))
                    Text(String(format: "%.3f / %.3f", r.measuredV, r.measuredA))
                }
            }
        }.font(.system(.caption, design: .monospaced))
        Divider()
        Text("New settings  ·  0–30 V  ·  0–3 A").foregroundStyle(.secondary)
        select($supplyChannel)
        HStack { field("V", $volts); field("A", $amps) }
        Button("Apply \(selected.label) with all outputs off") { confirmSupply = true }
            .disabled(!settings.valid || sample.output != "Off" || sample.tracking != "Independent")
            .confirmationDialog("Set \(selected.label) to \(volts) V with a limit of \(amps) A?", isPresented: $confirmSupply, titleVisibility: .visible) {
                Button("Apply settings") { instek.run { try await $0.perform { try $0.apply(settings, to: selected) } } }
            } message: { Text("This sends master OFF for CH1, CH2 and CH3 before changing the selected channel.") }
    }
}
