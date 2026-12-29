import SwiftUI

struct OtherBenchChecks: View {
    @Bindable var book: BenchNotebook
    @State private var load = "Mixer"
    @State private var hz = "20000"

    private var entry: Binding<String> {
        let key = load + hz
        return Binding(get: { book.run.responseNotes[key] ?? "" }, set: { value in
            book.run.responseNotes[key] = value
        })
    }

    var body: some View {
        switch book.step {
        case .response:
            Text("Optional · small signal").font(.headline)
            warning("Use a separate, verified differential setup. One P6100 cannot measure phase. Never join the winding returns.")
            Text("Log simultaneous measurements from calibrated channels. Compare full and half drive. Start at 20 kHz if checking the filter.")
            Picker("Load", selection: $load) {
                ForEach(BenchRun.loads, id: \.self) { Text($0).tag($0) }
            }.pickerStyle(.segmented)
            Text(load == "Mixer" ? "Use the checked mixer load from step 2."
                 : load == "Light" ? "200 kΩ ±0.1% · 125 mW · 150 V"
                 : "2.74 kΩ ±0.1% · 250 mW · 200 V")
            Picker("Frequency", selection: $hz) {
                ForEach(BenchRun.frequencies, id: \.self) { Text("\($0) Hz").tag($0) }
            }
            Text(hz == "20" ? "Model input at 20 Hz · 24.3 mV RMS" : "Model input · 100 mV RMS")
            TextField("Sample, input, output, phase, half-drive repeat and trace reference",
                      text: entry, axis: .vertical)
                .lineLimit(4...8).id(load + hz)
            Text("Each load and frequency has its own entry.").font(.caption)
        case .powered:
            Text("Preparation only · 20 Hz to 20 kHz").font(.headline)
            warning("Stop here. Keep power off. No powered test is enabled. Never use the one-probe setup for this sweep.")
            Text("The covered fixture needs a power driver and differential probes rated for the peak across the winding and from either lead to earth.")
            Text("Check working voltage and temperature for both 100 kΩ ±1%, 0.5 W resistors. Verify the 2.7 nF ±5% capacitor’s AC rating across the band.")
            Text("Reference parts · Yageo MFR50SFTE52-100K, 300 V series limit. KEMET R76UI127050H4J, 2,000 V DC / 700 V AC. Check frequency derating.")
            Text("115 V RMS is the fixture ceiling across P–B. The equipment may require less. Never use this value as a drive setting.")
            TextField("Missing ratings and equipment", text: $book.run.poweredNotes, axis: .vertical).lineLimit(2...5)
        case .mute:
            Text("Separate 3.3 V clock fixture").font(.headline)
            Text("Leave the transformer and amp disconnected. Use the current-limited clock fixture. Check each timer while the clock runs. Both outputs should stay high.")
            Text("On loss of clock, measure from the last rising TRIG edge to the falling output edge. Repeat for B. Save each trace.")
            TextField("Timer A  ·  µs", text: $book.run.timerA)
            TextField("Timer B  ·  µs", text: $book.run.timerB)
            Text("Model range · 24.12–26.45 µs").font(.callout)
            warning("Check the two mute switches separately. Timer widths alone cannot verify closure.")
            TextField("Fixture ID, trace files and observations", text: $book.run.muteNotes, axis: .vertical).lineLimit(3...5)
        default: EmptyView()
        }
    }
}
