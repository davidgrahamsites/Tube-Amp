import Foundation

struct SweepRead: Sendable {
    let minMV: Double
    let maxMV: Double
    let hz: Double
    let rms: Double
    var peak: Double { maxMV - minMV }

    init(target: Double, screen: Data, samples: Data) throws {
        let v = try ScreenMeter.read(screen)
        guard abs(v.hz/target - 1) < 0.01 else {
            throw ScopeFailure("CH1 reads \(v.hz) Hz at \(target) Hz. Check trigger and timebase.")
        }
        minMV = v.minMV
        maxMV = v.maxMV
        hz = v.hz
        rms = try Self.wholeCycles(samples)
    }

    // Same complete-cycle window as the first sweep. No assumed conversion to volts.
    private static func wholeCycles(_ samples: Data) throws -> Double {
        var armed = false
        var marks = [Int]()
        for (i, code) in samples.enumerated() {
            if code < 110 { armed = true }
            if code >= 130 && armed { marks.append(i); armed = false }
        }
        guard samples.count == 15000, !samples.contains(0), !samples.contains(255),
              let start = marks.first, let end = marks.last, start < end else {
            throw ScopeFailure("Missing complete CH1 cycles or clipped data.")
        }
        let values = samples[start..<end]
        let n = Double(values.count)
        let average = values.reduce(0.0) { $0 + Double($1) } / n
        let sum = values.reduce(0.0) { total, code in
            let delta = Double(code) - average
            return total + delta * delta
        }
        return sqrt(sum/n)
    }
}

struct SweepPoint: Sendable {
    let hz: Double
    let reads: [SweepRead]
    var peaks: [Double] { reads.map(\.peak) }
    var mean: Double { peaks.reduce(0,+) / Double(reads.count) }
    var rms: Double { reads.map(\.rms).reduce(0,+) / Double(reads.count) }
    static func load(_ dir: URL, index: Int) throws -> Self {
        let hz = SequenceDriver.frequencies[index]
        let key = String(format: "%02d", index+1)
        let reads = try (1...3).map { sample in
            let name = "\(key)-\(sample)"
            return try SweepRead(target: hz, screen: Data(contentsOf: dir.appendingPathComponent(name+".png")),
                                 samples: Data(contentsOf: dir.appendingPathComponent(name+".bin")))
        }
        return Self(hz: hz, reads: reads)
    }
}

struct SweepLevel: Identifiable, Sendable {
    var id: Double { hz }
    let hz: Double
    let mv: Double
}

enum SweepSummary {
    static let header = "rigol_Hz,scope1_Hz,scope2_Hz,scope3_Hz,Vpp1_mV,Vpp2_mV,Vpp3_mV,mean_mVpp,min_mVpp,max_mVpp,mean_dB_re_1kHz,raw_RMS_dB_re_1kHz"

    static func csv(_ points: [SweepPoint]) throws -> String {
        guard points.map(\.hz) == SequenceDriver.frequencies, points.allSatisfy({ $0.reads.count == 3 }),
              let ref = points.first(where: { $0.hz == 1000 }) else { throw ScopeFailure("Sweep incomplete.") }
        var csv = header + "\n"
        for p in points {
            var row = [p.hz] + p.reads.map(\.hz) + p.peaks
            row += [p.mean, p.peaks.min()!, p.peaks.max()!]
            row += [20*log10(p.mean/ref.mean),20*log10(p.rms/ref.rms)]
            csv += row.map { String($0) }.joined(separator: ",") + "\n"
        }
        return csv
    }

    static func levels(_ file: URL) throws -> [SweepLevel] {
        let text = try String(contentsOf: file, encoding: .utf8)
        let rows = text.split(whereSeparator: \.isNewline)
        let grid = SequenceDriver.frequencies
        guard rows.first.map(String.init) == header, rows.count == grid.count + 1 else {
            throw ScopeFailure("Expected a 31-point Scope Link sweep CSV.")
        }
        return try zip(rows.dropFirst(),grid).map { row, hz in
            let fields = row.split(separator: ",", omittingEmptySubsequences: false)
            let numbers = fields.compactMap { Double($0) }
            guard fields.count == 12, numbers.count == 12, numbers.allSatisfy(\.isFinite),
                  numbers[0] == hz, numbers[1...3].allSatisfy({ abs($0/hz-1) < 0.01 }),
                  numbers[4...7].allSatisfy({$0>0}),
                  abs(numbers[4...6].reduce(0,+)/3 - numbers[7]) < 0.00051 else {
                throw ScopeFailure("Invalid sweep row at \(hz) Hz.")
            }
            return SweepLevel(hz: hz, mv: numbers[4...6].reduce(0,+)/3)
        }
    }
}
