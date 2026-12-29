import SwiftUI

struct BenchPanel: View {
    @Bindable var book: BenchNotebook
    let feed: LiveFeed
    @State private var resetAll = false
    @State private var resetLevels = false
    private var run: BenchRun { book.run }
    private var step: BenchStep { book.step }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("RENEGADE  /  T05").font(.system(.caption, design: .monospaced, weight: .semibold))
                Spacer()
                Button("New record", systemImage: "plus") { resetAll = true }
                    .controlSize(.small)
            }
            Picker("Bench test", selection: $book.step) {
                Section("Mable MATR0206 · 1 kHz") {
                    ForEach(BenchStep.allCases.prefix(6)) { stage in
                        Text("\(stage.rawValue + 1)    \(stage.name)").tag(stage)
                    }
                }
                Section("Separate checks") {
                    ForEach(BenchStep.allCases.suffix(3)) { stage in Text(stage.name).tag(stage) }
                }
            }
            .labelsHidden().frame(maxWidth: .infinity)
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    content
                    if run.started && step.rawValue <= BenchStep.review.rawValue {
                        Button("Clear AC readings and edit setup…") { resetLevels = true }
                            .font(.callout).buttonStyle(.link)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(3)
            }
            .id(step)
            .textFieldStyle(.roundedBorder)
            if !book.issue.isEmpty { Text(book.issue).font(.caption).foregroundStyle(.orange) }
            if !book.notice.isEmpty { Text(book.notice).font(.caption).textSelection(.enabled) }
            Divider()
            HStack {
                Button("Back", systemImage: "chevron.left") {
                    if let previous = step.previous { book.step = previous }
                }.disabled(step.previous == nil)
                Spacer()
                if step.next != nil {
                    Button(step == .review ? "Other checks" : "Next") {
                        if let next = step.next { book.step = next }
                    }.buttonStyle(.borderedProminent)
                }
            }
            HStack {
                Button("Copy report", systemImage: "doc.on.doc") { book.copy() }
                Button("Save record…", systemImage: "square.and.arrow.down") { book.save() }
                Spacer()
            }.controlSize(.small)
        }
        .padding(14)
        .frame(width: 355)
        .background(.quaternary.opacity(0.6), in: RoundedRectangle(cornerRadius: 14))
        .alert("Replace the current draft?", isPresented: $resetAll) {
            Button("New record", role: .destructive) { book.run = BenchRun(); book.step = .windings }
            Button("Cancel", role: .cancel) {}
        } message: { Text("Save the record first to keep the readings, notes and attached frames.") }
        .alert("Clear the three AC readings?", isPresented: $resetLevels) {
            Button("Clear readings", role: .destructive) { book.run.clearLevels(); book.step = .windings }
            Button("Cancel", role: .cancel) {}
        } message: { Text("This also removes the attached frames from this draft. Saved records stay on disk.") }
    }

    @ViewBuilder private var content: some View {
        switch step {
        case .windings:
            Text("Find the lower resistance end").font(.headline)
            if run.started && !run.ready {
                warning("Save this draft before clearing AC readings. Confirm all setup limits before starting a new set.")
            }
            Text("Disconnect the amp, source and load. Check the terminal labels. Let the transformer reach room temperature.")
            Group {
                field("Sample ID", $book.run.sample, "Transformer label")
                field("Room", $book.run.temperature, "Optional", "°C")
                Toggle("I confirmed B is the center tap.", isOn: $book.run.identified)
                Text("Measure each half. Include meter accuracy, counts and contact variation in each ± limit.").font(.callout)
                field("B to P1", $book.run.p1, "Resistance", "Ω")
                field("P1 ±", limit(.p1), "Error limit", "Ω")
                field("B to P2", $book.run.p2, "Resistance", "Ω")
                field("P2 ±", limit(.p2), "Error limit", "Ω")
            }.disabled(run.started)
            if let end = run.end, run.identifiedEnd {
                cue("Use \(end) as P. Check polarity separately. Insulate the other P, the 4 Ω tap and any spare leads separately.")
            } else {
                warning("Confirm the sample and tap. Enter both error limits. Stop if the ranges touch or overlap. Recheck the contacts.")
            }
        case .load:
            Text("Check the disconnected load").font(.headline)
            Picker("Load", selection: $book.run.load) {
                ForEach(MixerLoad.allCases, id: \.self) { Text($0.rawValue).tag($0) }
            }.disabled(run.started)
            Text("Use \(run.load.part). Connect the resistor or pair in parallel with 2.7 nF ±5% film or C0G rated ≥50 V DC.")
            Group {
                field("Load", $book.run.pair, "Measure off circuit", "kΩ")
                field("Load ±", limit(.load), "Error limit", "kΩ")
                field("Capacitor", $book.run.cap, "Markings and rating")
                Toggle("I checked the values and ratings.", isOn: $book.run.loadChecked)
            }.disabled(run.started)
            Text("Allow the reading to settle. Keep the full measured range inside \(run.load.rangeLabel) kΩ.").font(.callout)
            if run.loadReady {
                cue("With the source unplugged, fit the load across \(run.end ?? "P") and B. Keep it there for all three readings.")
            } else {
                warning("Check step 1, the off-circuit load and capacitor markings before connecting.")
            }
            Text("First check only. The powered sweep needs separate ratings.").font(.callout)
        case .before, .output, .after:
            BenchLevel(book: book, feed: feed)
        case .review:
            Text("1 kHz loaded voltage gain").font(.headline)
            Toggle("All three readings used a clean sine with the same load and volume.", isOn: $book.run.clean)
                .disabled(BenchRun.levels.contains { run.rms($0) == nil })
            if let gain = run.gain {
                if run.gainBounds != nil {
                    cue(run.method == .meter ? "Meter ratio · check both AC ranges at 1 kHz" : "Approximate scope ratio")
                } else {
                    Text("Raw ratios only · hold").font(.headline)
                }
                metric("Using first input", gain.first, "V/V")
                metric("Using repeat input", gain.repeatGain, "V/V")
                metric("Input change", gain.changeMV, "mV RMS")
                metric("Input drift", gain.changePercent, "%")
                if let range = run.gainBounds {
                    Text("Gain range  \(BenchRun.format(range.lowerBound))–\(BenchRun.format(range.upperBound)) V/V")
                } else {
                    warning(run.levelIssue ?? "Recheck readings and error limits.")
                }
                Text("Sequential readings cannot establish phase. Check probe loading separately.").font(.callout)
            } else {
                warning("Check the setup and all three positive readings. Confirm the sine stayed clean before using the gain.")
            }
            TextField("Source, observations and exceptions", text: $book.run.notes, axis: .vertical).lineLimit(3...6)
            Text("One local draft is kept. Save the record before starting a new sample.").font(.caption).foregroundStyle(.secondary)
        case .response, .powered, .mute:
            OtherBenchChecks(book: book)
        }
    }

    private func limit(_ name: ReadingLimit) -> Binding<String> {
        Binding(get: { book.run.bounds?[name.rawValue] ?? "" }, set: { book.run.setLimit(name.rawValue, $0) })
    }
    private func field(_ name: String, _ value: Binding<String>, _ hint: String, _ unit: String = "") -> some View {
        HStack {
            Text(name).frame(width: 77, alignment: .leading)
            TextField(hint, text: value).accessibilityLabel(name)
            if !unit.isEmpty { Text(unit) }
        }
    }
    private func metric(_ title: String, _ value: Double, _ unit: String) -> some View {
        LabeledContent(title) { Text("\(BenchRun.format(value)) \(unit)").monospacedDigit().bold() }
    }
}

func cue(_ text: String) -> some View {
    Label(text, systemImage: "checkmark.circle").foregroundStyle(.primary).font(.callout.weight(.medium))
}
func warning(_ text: String) -> some View {
    Label(text, systemImage: "exclamationmark.triangle").font(.callout.weight(.medium))
        .padding(9).frame(maxWidth: .infinity, alignment: .leading)
        .background(.orange.opacity(0.14), in: RoundedRectangle(cornerRadius: 8))
}
