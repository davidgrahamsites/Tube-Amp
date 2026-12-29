import Foundation

enum SweepChecks {
    private final class ShutdownPort: InstrumentPort {
        let stuck: Bool
        var history: [String] = []
        private var offWrites = 0

        init(stuck: Bool) { self.stuck = stuck }

        func send(_ command: String) throws {
            history.append(command)
            guard command == "OUTP OFF" else { throw ScopeFailure("Unexpected shutdown write.") }
            offWrites += 1
        }

        func query(_ command: String) throws -> String {
            if command == "*IDN?" { return "RIGOL TECHNOLOGIES,DG1022,fixture,1" }
            history.append(command)
            guard command == "OUTP?" else { throw ScopeFailure("Unexpected shutdown query.") }
            return stuck || offWrites < 2 ? "ON" : "OFF"
        }
    }

    static func run(_ root: URL) throws {
        func require(_ ok: Bool, _ reason: String) throws {
            if !ok { throw ScopeFailure(reason) }
        }
        var twoVolts = [UInt8](repeating: 0, count: 72)
        twoVolts[4] = 1
        twoVolts[68] = 1
        twoVolts[12] = 1
        twoVolts[16] = 0x40  // 2.0 V/div
        twoVolts[20] = 7
        twoVolts[52] = 0x41  // 10.0 ms/div
        twoVolts[53] = 0x20
        twoVolts[56] = 3
        let probe = WaveTrace(samples: [127, 128], scale: try TraceScale(twoVolts, channel: 1))
        let ms10 = try RangeControl.timebase(probe, channel: 1, millivolts: 2000)
        try require(ms10 == 10000, "2 V/div at 10 ms/div")
        try require((try? RangeControl.timebase(probe, channel: 1, millivolts: 500)) == nil, "Wrong sweep range")
        try require((try? RangeControl.timebase(probe, channel: 2, millivolts: 2000)) == nil, "Wrong sweep channel")
        print("PASS range check at 2 V/div")
        for stuck in [false, true] {
            let port = ShutdownPort(stuck: stuck)
            let generator = try Rigol(port)
            var retries = 0
            var failed = false
            do { try generator.off(.one) { _ in retries += 1 } }
            catch { failed = true }
            let attempts = stuck ? 3 : 2
            try require(failed == stuck, "DG1022 shutdown outcome")
            try require(retries == attempts - 1, "DG1022 shutdown retry count")
            let expected = Array(repeating: ["OUTP OFF", "OUTP?"], count: attempts).flatMap { $0 }
            try require(port.history == expected, "DG1022 shutdown must only send OFF and verify each attempt")
        }
        print("PASS DG1022 shutdown · one retry recovers, stuck ON stops at three attempts, no ON writes")
        try require(SequenceDriver.frequencyField(16000) == "16000" &&
                    SequenceDriver.frequencyField(20000) == "20000" &&
                    SequenceDriver.frequencyField(31.5) == "31.5", "Frequency command format")
        let dir = root.appendingPathComponent("readings")
        let prior = try SweepSummary.levels(root.appendingPathComponent("sweep.csv"))
        try require(prior.count == 31 && prior.first?.hz == 20 && prior.last?.hz == 20000, "Sweep grid")
        let rows = try String(contentsOf: root.appendingPathComponent("captures.csv"), encoding: .utf8)
            .split(whereSeparator: \.isNewline).dropFirst().map { $0.split(separator: ",") }
        try require(rows.count == 93, "Sweep fixtures")
        let points = try prior.indices.map { try SweepPoint.load(dir, index: $0) }
        for (i,p) in points.enumerated() {
            try require(abs(p.mean - prior[i].mv) < 1e-9, "Mean amplitude")
            for (n,v) in p.reads.enumerated() {
                let r = rows[i*3+n]
                try require(abs((Double(r[3]) ?? 0) - v.hz) < 0.000001 && Double(r[4]) == v.minMV &&
                            Double(r[5]) == v.maxMV, "LCD value")
                try require(Int(r[7]) == RangeControl.target(p.hz), "Timebase")
                try require(abs((Double(r[8]) ?? -1) - v.rms) < 0.00001, "Raw amplitude")
            }
        }
        let csv = try SweepSummary.csv(points)
        try require(csv.split(separator: "\n").count == 32, "Sweep export")
        try require((try? SweepSummary.csv(Array(points.dropLast()))) == nil, "Incomplete sweep")
        let idle = try Data(contentsOf: root.appendingPathComponent("restored.png"))
        try ScreenMeter.checkSetup(idle)
        try require((try? ScreenMeter.read(idle)) == nil, "Idle reading")
        let other = try Data(contentsOf: root.appendingPathComponent("dc.png"))
        try require((try? ScreenMeter.checkSetup(other)) == nil, "Wrong menu")
        let img = try Data(contentsOf: dir.appendingPathComponent("01-1.png"))
        let raw = try Data(contentsOf: dir.appendingPathComponent("01-1.bin"))
        try require((try? SweepRead(target: 80,screen: img,samples: raw)) == nil, "Stale tone")
        try require((try? SweepRead(target: 20,screen: img,samples: Data(repeating: 128,count:15000))) == nil,
                    "Flat trace")
        print("PASS audio sweep · 93 LCD and RMS pairs, 31 means, timebases, CSV and rejection checks")
    }
}
