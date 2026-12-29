import AppKit
import SwiftUI

struct SweepAction {
    let enabled: Bool
    let show: () -> Void
}

private struct SweepActionKey: FocusedValueKey {
    typealias Value = SweepAction
}

extension FocusedValues {
    var audioSweepAction: SweepAction? {
        get { self[SweepActionKey.self] }
        set { self[SweepActionKey.self] = newValue }
    }
}

struct SweepCommands: Commands {
    @FocusedValue(\.audioSweepAction) private var action
    var body: some Commands {
        CommandGroup(after: .appSettings) {
            Button("Audio Sweep · 20 Hz–20 kHz…") { action?.show() }
                .keyboardShortcut("s", modifiers: [.command, .shift])
                .disabled(action?.enabled != true)
            Button("Show Test Records") {
                let parent = SweepArchive.parent
                try? FileManager.default.createDirectory(at: parent, withIntermediateDirectories: true)
                NSWorkspace.shared.open(parent)
            }
        }
    }
}

struct SweepSheet: View {
    let feed: LiveFeed
    let instruments: InstrumentState
    @Environment(\.dismiss) private var dismiss
    @State private var model = SweepModel()

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Label("Audio sweep", systemImage: "chart.xyaxis.line").font(.title2.bold())
                Text("20 Hz – 20 kHz").font(.title3.monospacedDigit()).foregroundStyle(.secondary)
                Spacer()
                if !model.running {
                    Button("Done") { dismiss() }.keyboardShortcut(.cancelAction)
                }
            }
            Text("Rigol CH1  →  BNC cable  →  Siglent CH1").font(.headline)
            Text("200 mVpp sine   ·   0 V offset   ·   High Z   ·   31 frequencies   ·   3 readings each")
                .foregroundStyle(.secondary)
            if model.running {
                HStack {
                    Text("Sweep \(model.pass) of \(model.count)").bold()
                    ProgressView(value: Double(model.completed), total: Double(model.count * 31))
                    Text("\(model.completed) / \(model.count * 31)").monospacedDigit()
                }
            } else {
                HStack {
                    Picker("Sweeps", selection: $model.count) {
                        ForEach(1...4, id: \.self) { Text("\($0)").tag($0) }
                    }.pickerStyle(.segmented).frame(width: 215)
                    Spacer()
                    Picker("Reference", selection: Binding(get: { model.referenceURL }, set: { model.choose($0) })) {
                        Text("None").tag(URL?.none)
                        ForEach(model.history, id: \.self) { url in
                            Text(url.lastPathComponent).tag(Optional(url))
                        }
                    }.frame(width: 435)
                }
            }
            SweepChart(reference: model.reference, current: model.current)
            HStack {
                Text(model.status).foregroundStyle(model.failed ? Color.orange : Color.primary)
                    .lineLimit(3).fixedSize(horizontal: false, vertical: true)
                Spacer()
                if let last = model.current.last {
                    Text("\(last.hz.formatted()) Hz  ·  \(last.mv.formatted(.number.precision(.fractionLength(2)))) mVpp")
                        .monospacedDigit()
                }
            }
            if !model.finished.isEmpty && !model.running {
                HStack {
                    Picker("Show", selection: Binding(get: { model.selected }, set: { model.select($0) })) {
                        Text("Latest").tag(Int?.none)
                        ForEach(0..<model.finished.count, id: \.self) { index in
                            Text("Sweep \(index+1)").tag(Optional(index))
                        }
                    }.frame(width: 148)
                    Spacer()
                    if let d = model.difference {
                        Text("Max change \(d.formatted(.number.precision(.fractionLength(2)))) mVpp")
                    }
                    if let s = model.spread {
                        Text("Max spread \(s.formatted(.number.precision(.fractionLength(2)))) mVpp")
                    }
                }.font(.callout)
            } else if !model.running {
                Text("Set CH1 to DC, 1× and 50 mV/div. Use CH1 Vmax, Vmin and Freq in MEASURE rows 2, 3 and 5. Start enables Rigol CH1 only. The power supply stays out of the test.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Divider()
            HStack {
                if let folder = model.folder {
                    Button("Show record", systemImage: "folder") { NSWorkspace.shared.open(folder) }
                }
                Button("All records") { NSWorkspace.shared.open(SweepArchive.parent) }
                Spacer()
                if model.running {
                    Button("Stop sweep", role: .destructive) { model.stop() }
                        .disabled(model.stopping).buttonStyle(.borderedProminent).tint(.red)
                } else {
                    Text("About \(model.count * 5) min").foregroundStyle(.secondary)
                    Button(model.count == 1 ? "Start sweep" : "Start \(model.count) sweeps") {
                        model.start(feed, instruments)
                    }.buttonStyle(.borderedProminent).disabled(feed.panelBusy || instruments.rigol.busy)
                }
            }
        }
        .padding(22).frame(width: 760)
        .interactiveDismissDisabled(model.running)
    }
}
