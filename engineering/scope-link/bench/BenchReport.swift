import Foundation

extension BenchRun {
    func report(at date: Date = .now) -> String {
        func field(_ value: String) -> String { value.isEmpty ? "—" : value }
        var rows = [
            "Scope Link  /  Renegade T05  /  \(date.ISO8601Format())",
            "Mable MATR0206  ·  Loose transformer  ·  1 kHz sine",
            "Sample  \(field(sample))    Room  \(field(temperature)) °C",
            "DC    B–P1  \(field(p1)) ± \(field(bounds?["p1"] ?? "")) Ω    B–P2  \(field(p2)) ± \(field(bounds?["p2"] ?? "")) Ω",
            "Lower resistance  \(end ?? "undetermined")    Terminals confirmed  \(identified ? "yes" : "no")",
            "Parallel load    \(load.rawValue)  \(load.part)    Measured  \(field(pair)) ± \(field(bounds?["load"] ?? "")) kΩ",
            "2.7 nF ±5% film or C0G, ≥50 V DC    Markings  \(field(cap))",
            "Low-level load checked  \(loadChecked ? "yes" : "no")    Setup checked  \(setupChecked ? "yes" : "no")",
            "Manual entry  ·  \(method.rawValue)    Instrument, ranges and source  \(field(instrument))",
            "Clean sine and unchanged setup confirmed  \(clean ? "yes" : "no")"
        ]
        for point in Self.levels {
            var line = "\(point.name)    \(field(values[point.key] ?? "")) \(method.unit(for: point))"
            line += "    ± \(field(bounds?[point.key] ?? "")) \(method.unit(for: point))"
            if method == .scopePP, let n = rms(point) {
                line += "    Sine estimate  \(Self.format(n)) \(ReadingMethod.scopeRMS.unit(for: point))"
            }
            rows.append(line)
            if let capture = frames[point.key] {
                rows.append("    USB evidence  \(capture.summary)    \(point.fileStem).\(capture.fileExtension)")
            }
        }
        if let g = gain {
            rows += [
                method == .meter ? "Meter ratio · verify 1 kHz accuracy on both ranges" : "Approximate scope ratio",
                "Gain before  \(Self.format(g.first)) V/V    Gain after  \(Self.format(g.repeatGain)) V/V",
                "Input drift  \(Self.format(g.changeMV)) mV RMS    \(Self.format(g.changePercent))%",
                "Sequential readings cannot establish phase. No hardware sign-off."
            ]
            if let band = gainBounds {
                rows.append("Gain range with reading errors  \(Self.format(band.lowerBound))–\(Self.format(band.upperBound)) V/V. Check probe loading separately.")
            } else {
                rows.append("HOLD · Raw ratios only. " + (levelIssue ?? "Check the limits."))
            }
        } else {
            rows.append("INCOMPLETE · No qualified gain calculation. Check setup, readings and sine shape.")
        }
        rows.append("Notes  \(field(notes))")
        for load in Self.loads {
            for hz in Self.frequencies {
                if let note = responseNotes[load + hz], !note.isEmpty {
                    rows.append("Separate small-signal record    \(load)    \(hz) Hz    \(note)")
                }
            }
        }
        if !poweredNotes.isEmpty { rows.append("Powered sweep ON HOLD    Planning only    \(poweredNotes)") }
        if !timerA.isEmpty || !timerB.isEmpty || !muteNotes.isEmpty {
            rows += ["Separate loose 3.3 V clock fixture    A  \(field(timerA)) µs    B  \(field(timerB)) µs",
                     "Timer widths do not verify switch conduction.    \(field(muteNotes))"]
        }
        return rows.joined(separator: "\n") + "\n"
    }
}

extension BenchStep {
    var fileStem: String { self == .before ? "1-input" : self == .output ? "2-output" : "3-repeat" }
}
