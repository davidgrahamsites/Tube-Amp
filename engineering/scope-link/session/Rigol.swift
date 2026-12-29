import Foundation

struct GeneratorReading: Codable, Equatable, Sendable {
    let channel: Int
    let outputOn: Bool
    let waveform: String
    let frequencyHz: Double
    let amplitude: Double
    let unit: String
    let offsetV: Double
    let loadOhms: String
}

enum RigolWave: String, CaseIterable, Codable, Sendable {
    case sine = "SIN", square = "SQU", ramp = "RAMP"
}

struct ToneSettings: Sendable {
    let wave: RigolWave
    let hz: Double
    let vpp: Double
    let highZ: Bool
    var valid: Bool { (1...100_000).contains(hz) && (0.02...3).contains(vpp) }
}

struct Rigol {
    private let port: InstrumentPort

    init(_ port: InstrumentPort) throws {
        try port.identify(vendor: "RIGOL", model: "DG1022")
        self.port = port
    }

    // Original DG1022 replies may include a channel name even on CH1.
    private func value(_ name: String, _ ch: BenchChannel) throws -> String {
        var result = try port.query(name + ch.suffix + "?").uppercased()
        if result.hasPrefix(ch.label + ":") {
            result = String(result.dropFirst(4)).trimmingCharacters(in: .whitespaces)
        }
        guard !result.isEmpty, !result.contains(":") else {
            throw ScopeFailure("Wrong channel or invalid \(name) reply.")
        }
        return result
    }

    private func output(_ ch: BenchChannel) throws -> Bool {
        switch try value("OUTP", ch) {
        case "0", "OFF": false
        case "1", "ON": true
        default: throw ScopeFailure("Unknown DG1022 output state.")
        }
    }

    func read(_ ch: BenchChannel) throws -> GeneratorReading {
        func numeric(_ name: String) throws -> Double {
            guard let result = try Double(value(name, ch)), result.isFinite else {
                throw ScopeFailure("Invalid DG1022 \(name) reply.")
            }
            return result
        }
        let load = try value("OUTP:LOAD", ch)
        let impedance: String
        if ["INF", "INFINITY", "INFINITE", "HIGHZ"].contains(load) || (Double(load) ?? 0) >= 1e30 {
            impedance = "High Z"
        } else if let ohms = Double(load), ohms.isFinite, ohms > 0 {
            impedance = String(ohms)
        } else { throw ScopeFailure("Check the DG1022 load setting.") }
        let unit = try value("VOLT:UNIT", ch)
        guard ["VPP","VRMS","DBM"].contains(unit) else { throw ScopeFailure("Unknown DG1022 unit.") }
        return try GeneratorReading(channel: ch.rawValue, outputOn: output(ch), waveform: value("FUNC", ch),
            frequencyHz: numeric("FREQ"), amplitude: numeric("VOLT"), unit: unit,
            offsetV: numeric("VOLT:OFFS"), loadOhms: impedance)
    }
    func read() throws -> [GeneratorReading] { try BenchChannel.allCases.map(read) }

    func issueOff(_ ch: BenchChannel) throws { try port.send("OUTP\(ch.suffix) OFF") }

    func confirmOff(_ ch: BenchChannel) throws {
        guard try !output(ch) else { throw ScopeFailure("Check the DG1022 output switch.") }
    }

    func off(_ ch: BenchChannel, retry: (Int) -> Void = { _ in }) throws {
        // Only OFF is safe to repeat. Always check the reply, including on cancellation.
        for attempt in 1...3 {
            if attempt > 1 { retry(attempt) }
            do {
                try issueOff(ch)
                Thread.sleep(forTimeInterval: attempt == 1 ? 0.25 : 0.65)
                try confirmOff(ch)
                return
            } catch {
                if attempt == 3 { throw error }
            }
        }
    }

    func checkContinuous(_ ch: BenchChannel) throws {
        if ch == .one {
            for mode in ["AM", "FM", "PM", "FSK", "SWE", "BURS"] {
                guard try ["OFF", "0"].contains(value(mode + ":STAT", ch)) else {
                    throw ScopeFailure("DG1022 must be in continuous mode. Check " + mode + ".")
                }
            }
        }
    }

    func start(_ settings: ToneSettings, on ch: BenchChannel) throws {
        try verify(read(ch), settings, enabled: false)
        try Task.checkCancellation()
        try port.send("OUTP\(ch.suffix) ON")
        guard try output(ch) else { throw ScopeFailure("DG1022 did not confirm output ON.") }
    }

    func apply(_ settings: ToneSettings, to ch: BenchChannel) throws {
        guard settings.valid else { throw ScopeFailure("Use 1–100000 Hz and 0.02–3 Vpp.") }
        guard try !output(ch) else { throw ScopeFailure("Switch \(ch.label) off before setup.") }
        func set(_ key: String, _ value: String) throws { try port.send(key + ch.suffix + " " + value) }
        // APPL can start an output. Only issue individual parameter commands.
        try set("FUNC", settings.wave.rawValue)
        try set("OUTP:LOAD", settings.highZ ? "INF" : "50")
        try set("VOLT:UNIT", "VPP")
        try set("VOLT:OFFS", "0")
        try set("FREQ", String(settings.hz))
        try set("VOLT", String(settings.vpp))
        try verify(read(ch), settings, enabled: false)
    }

    func verify(_ actual: GeneratorReading, _ settings: ToneSettings, enabled: Bool) throws {
        guard settings.valid, actual.outputOn == enabled, actual.waveform == settings.wave.rawValue,
              actual.unit == "VPP", actual.offsetV == 0,
              abs(actual.frequencyHz - settings.hz) <= settings.hz * 0.000001,
              abs(actual.amplitude - settings.vpp) <= 0.0005,
              settings.highZ ? actual.loadOhms == "High Z" : Double(actual.loadOhms) == 50
        else { throw ScopeFailure("DG1022 settings differ. Check the front panel.") }
    }
}
