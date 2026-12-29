import SwiftUI

struct BenchLevel: View {
    @Bindable var book: BenchNotebook
    let feed: LiveFeed
    private var run: BenchRun { book.run }
    private var step: BenchStep { book.step }
    private var selected: String { run.end ?? "P" }
    private var entry: Binding<String> {
        let key = step.key
        return Binding(get: { book.run.values[key] ?? "" }, set: { value in
            if book.run.clean { book.run.clean = false }
            book.run.values[key] = value
        })
    }

    var body: some View {
        Text("1 kHz sine · loose transformer").font(.headline)
        if step == .before {
            warning("Use a battery source. Disconnect the charger, USB, dock and other wired equipment. Keep scope earth intact. Leave CH2 empty. Never join 0 to B.")
            Text("With volume at zero, connect the headphone tip to 8 Ω and sleeve to 0. Leave the ring open. Keep the amp disconnected.")
            if run.method != .meter {
                Text("Check probe compensation. Use CH1, DC coupling, 10× on probe and channel, 200 µs/div.")
            }
            Group {
                Picker("Read from", selection: $book.run.method) {
                    ForEach(ReadingMethod.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                }
                TextField("Instrument, ranges and source", text: $book.run.instrument, axis: .vertical).lineLimit(1...3)
                if run.method == .meter {
                    Text("Use the same battery meter throughout. Check AC accuracy at 100 mV and 1.6 V at 1 kHz. Remove the scope probe before meter readings.").font(.callout)
                }
                Toggle("I checked the source and isolation.", isOn: $book.run.setupChecked)
            }.disabled(run.started)
        } else {
            warning("Pause playback. Lift the tip first. Remove the clip. Move both contacts. Keep 0 separate from B. Keep CH2 empty.")
        }
        if !run.mayRecord(step) {
            Text("Finish the earlier readings and setup first.").foregroundStyle(.secondary)
        } else {
            if step == .output {
                Text(run.method == .meter ? "Meter COM to B. Red lead to \(selected)." : "Clip to B. Tip to \(selected). Select 1 V/div.")
                Text("Resume at the same volume. Expect roughly 1.58 V RMS. Near 3.16 V, stop and check the terminals.")
            } else {
                Text(run.method == .meter ? "Meter COM to 0. Red lead to 8 Ω." : "Clip to 0. Tip to 8 Ω. Select 50 mV/div.")
                Text(step == .before
                     ? "Raise the level slowly to 100 mV RMS (283 mV pp). Stop if the sine flattens."
                     : "Resume without changing volume or load. Record the repeat reading. Stop playback.")
            }
            HStack {
                TextField("Manual reading", text: entry)
                    .accessibilityLabel(step.name).font(.system(.title3, design: .monospaced))
                Text(run.method.unit(for: step)).bold()
            }
            HStack {
                Text("±")
                TextField("Absolute error limit", text: Binding(
                    get: { book.run.bounds?[step.key] ?? "" },
                    set: { book.run.setLimit(step.key, $0) }
                )).accessibilityLabel("Absolute error for \(step.name)")
                Text(run.method.unit(for: step))
            }
            Text("Use the 1 kHz error for this range. Include the probe and display resolution.").font(.caption)
            if let v = run.rms(step), run.method == .scopePP {
                Text("Sine estimate  \(BenchRun.format(v)) \(ReadingMethod.scopeRMS.unit(for: step))")
            } else if run.rms(step) == nil && !(run.values[step.key] ?? "").isEmpty {
                warning("Enter a positive number. Use a decimal point and the units shown.")
            }
            if run.method != .meter {
                HStack {
                    if let frame = run.frames[step.key] {
                        Label(frame.date.formatted(date: .omitted, time: .standard), systemImage: "paperclip")
                        Button("Remove") { book.run.frames[step.key] = nil }
                    } else {
                        Button("Attach live frame", systemImage: "paperclip") { book.attach(feed) }
                            .disabled(!feed.live || feed.mode == .ch2 || book.showGuide)
                    }
                }
                Text("Read the scope by hand. Leave USB disconnected from the battery source. Attach frames only on an independent computer.").font(.caption).foregroundStyle(.secondary)
            }
        }
    }
}
