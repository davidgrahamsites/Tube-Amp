import Foundation

// Accessed by one run actor. Inspect the command log only after its task returns.
private final class RunPort: InstrumentPort, @unchecked Sendable {
    enum Case: CaseIterable { case sweep, readOnly, interrupted, lostOnReply, badOff, badReadback, alreadyOn, ch3Missing, meterFailed, badFrequency }
    let test: Case
    let supply: Bool
    var on: Bool
    var writes = [String]()
    var frequency = "1000"
    var sourceStarted = false
    init(_ test: Case, supply: Bool) {
        self.test = test
        self.supply = supply
        self.on = test == .alreadyOn && !supply
    }
    func send(_ cmd: String) throws {
        writes.append(cmd)
        if cmd.hasPrefix("FREQ ") { frequency = String(cmd.dropFirst(5)) }
        if cmd == "OUT1" || cmd == "OUTP ON" {
            on = true
            sourceStarted = true
            if !supply && test == .lostOnReply { throw ScopeFailure("Uncertain ON command") }
        }
        if cmd == "OUT0" || cmd == "OUTP OFF" {
            if !supply && test == .badOff { throw ScopeFailure("OFF failed") }
            on = false
        }
    }
    func query(_ cmd: String) throws -> String {
        if cmd == "*IDN?" { return supply ? "GW INSTEK,GPD-3303S,fixture,V2.11" : "RIGOL,DG1022,fixture,1" }
        if cmd == "STATUS?" { return on ? "11010110" : "00010010" }
        if cmd.hasPrefix("VSET") { return test == .badReadback ? "32.000V" : "1.250V" }
        if cmd.hasPrefix("ISET") { return "0.050A" }
        if cmd.hasPrefix("VOUT") { return on ? "1.250V" : "0.000V" }
        if cmd.hasPrefix("IOUT") && test == .meterFailed && on { throw ScopeFailure("Meter failed") }
        if cmd.hasPrefix("IOUT") { return "0.000A" }
        if cmd.hasSuffix(":STAT?") { return "OFF" }
        switch cmd.replacingOccurrences(of: ":CH2", with: "") {
        case "OUTP?": return on ? "ON" : "OFF"
        case "FREQ?": return frequency
        case "FUNC?": return "SIN"
        case "VOLT?": return "0.100"
        case "VOLT:OFFS?": return "0"
        case "VOLT:UNIT?": return "VPP"
        case "OUTP:LOAD?": return "Infinity"
        default: throw ScopeFailure("Unexpected \(cmd)")
        }
    }
}

extension LiveFeedChecks {
    static func checkRuns(image: DisplayCapture) async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        for test in RunPort.Case.allCases {
            let g = RunPort(test, supply: false)
            let p = RunPort(test, supply: true)
            let path = root.appendingPathComponent(String(describing: test))
            let rail = RailSettings(volts: 1.25, amps: 0.05)
            let power = PowerPlan(ch1: rail, ch2: rail, includeFixedCH3: test != .ch3Missing)
            let signal = SignalPlan(channel: .one, wave: .sine, frequenciesHz: [100, test == .badFrequency ? -1 : 1000],
                                    vpp: 0.1, highZ: true)
            let monitor = test == .readOnly
            let plan = RunPlan(signal: monitor ? nil : signal, supply: monitor ? nil : power, scopeChannel: .one,
                               readingsPerStep: 2, settleMS: 0, intervalMS: 100,
                               monitorRigol: monitor, monitorInstek: monitor)
            let runner = AutomatedRun(scope: TestScope(.steady, image: image), rigol: { try Rigol(g) },
                instek: { _ in try Instek(p) }, report: { event in
                    if case .progress(1) = event, test == .interrupted {
                        withUnsafeCurrentTask { $0?.cancel() }
                    }
                })
            let result = await Task { try await runner.execute(plan, port: "fixture", folder: path) }.result
            let message: String
            switch result {
            case .success: message = ""
            case .failure(let error): message = error.localizedDescription
            }
            try require(message.isEmpty == (test == .sweep || monitor), "Wrong result for \(test) \(message)")
            try require(!p.on, "Supply still on after \(test)")
            if ![.alreadyOn, .badOff].contains(test) { try require(!g.on, "Rigol still on after \(test)") }
            switch test {
            case .sweep:
                try require(g.writes.filter { $0 == "OUTP ON" }.count == 2 && g.writes.last == "OUTP OFF" &&
                            p.writes.filter { $0 == "OUT1" }.count == 1 && p.writes.last == "OUT0",
                            "Wrong sweep switching order")
                try require(FileManager.default.fileExists(atPath: path.appendingPathComponent("CH1-4.csv").path), "Missing last trace")
            case .badOff:
                try require(message.contains("OFF unconfirmed") && p.writes.last == "OUT0", "Missed shutdown fault")
            case .lostOnReply, .interrupted:
                try require(g.sourceStarted && g.writes.last == "OUTP OFF" && p.writes.last == "OUT0", "Interrupted cleanup failed")
            case .badReadback: try require(!p.sourceStarted && !g.sourceStarted, "Used wrong target")
            case .meterFailed: try require(!g.sourceStarted && p.writes.last == "OUT0", "Supply failure did not abort")
            default: try require(g.writes.isEmpty && p.writes.isEmpty, "Read-only or blocked run sent writes")
            }
            print("PASS run · \(test)")
        }
    }
}
