import Foundation

struct RailReading: Codable, Sendable {
    let channel: Int
    let setV: Double
    let limitA: Double
    let measuredV: Double
    let measuredA: Double
}

struct SupplyReading: Codable, Sendable {
    let status: String
    let tracking: String
    let output: String
    let rails: [RailReading]
}

struct RailSettings: Codable, Sendable {
    let volts: Double
    let amps: Double
    var valid: Bool {
        (0...30).contains(volts) && (0...3).contains(amps) &&
            [volts, amps].allSatisfy { abs($0 * 1000 - ($0 * 1000).rounded()) < 0.000001 }
    }
}

struct Instek {
    private let port: InstrumentPort
    private let firmware: String
    init(_ port: InstrumentPort) throws {
        firmware = try port.identify(vendor: "GW INSTEK", model: "GPD-3303S")
        self.port = port
    }

    func read() throws -> SupplyReading {
        let raw = try port.query("STATUS?")
        let bits = Array(raw.utf8)
        var mode = "Unknown", output = "Unknown"
        // V2.11 advertises BAUD and LOCAL in HELP?. X303S manual p. 50, bits 6–7 = 10 at 9600.
        if firmware == "V2.11", bits.count == 8, raw.hasSuffix("10"), bits.allSatisfy({ $0 == 48 || $0 == 49 }) {
            mode = switch String(raw.dropFirst(2).prefix(2)) {
            case "01": "Independent"
            case "11": "Series"
            case "10": "Parallel"
            default: "Unknown"
            }
            output = bits[5] == 49 ? "On" : "Off"
        }
        let rails = try BenchChannel.allCases.map { ch in
            let id = ch.rawValue
            return try RailReading(channel: id, setV: port.number("VSET\(id)?", unit: "V"),
                limitA: port.number("ISET\(id)?", unit: "A"),
                measuredV: port.number("VOUT\(id)?", unit: "V"),
                measuredA: port.number("IOUT\(id)?", unit: "A"))
        }
        return SupplyReading(status: raw, tracking: mode, output: output, rails: rails)
    }

    func issueOff() throws { try port.send("OUT0") }

    func confirmOff() throws {
        guard try read().output == "Off" else { throw ScopeFailure("Check all supply outputs on the front panel.") }
    }

    func off() throws {
        try issueOff()
        try confirmOff()
    }

    func prepare(_ plan: PowerPlan) throws {
        try plan.validate()
        let old = try read()
        guard old.tracking == "Independent", old.output == "Off" else {
            throw ScopeFailure("Check tracking and master output.")
        }
        try off()
        for (i, rail) in [plan.ch1, plan.ch2].enumerated() {
            try Task.checkCancellation()
            try port.send(String(format: "ISET%d:%.3f", i + 1, rail.amps))
            try port.send(String(format: "VSET%d:%.3f", i + 1, rail.volts))
        }
        try verify(read(), plan, enabled: false)
    }

    func verify(_ reading: SupplyReading, _ plan: PowerPlan, enabled: Bool) throws {
        try plan.validate()
        guard reading.output == (enabled ? "On" : "Off"), reading.tracking == "Independent",
              reading.rails.count == 2 else { throw ScopeFailure("Unexpected Instek output or tracking mode.") }
        for (rail, target) in zip(reading.rails, [plan.ch1, plan.ch2]) {
            guard abs(rail.setV - target.volts) < 0.0005, abs(rail.limitA - target.amps) < 0.0005 else {
                throw ScopeFailure("Instek CH\(rail.channel) settings differ from the run plan.")
            }
        }
    }

    func start(_ plan: PowerPlan) throws {
        try verify(read(), plan, enabled: false)
        try Task.checkCancellation()
        try port.send("OUT1")
        try verify(read(), plan, enabled: true)
    }

    func apply(_ settings: RailSettings, to ch: BenchChannel) throws {
        guard settings.valid else { throw ScopeFailure("Use 0–30 V and 0–3 A. Use up to three decimals.") }
        let initial = try read()
        guard initial.output == "Off", initial.tracking == "Independent" else {
            throw ScopeFailure("Confirm Independent mode and all outputs off.")
        }
        // Explicit master OFF before any programmed change. Single-channel edits keep all rails off.
        try off()
        let id = ch.rawValue
        try port.send(String(format: "ISET%d:%.3f", id, settings.amps))
        try port.send(String(format: "VSET%d:%.3f", id, settings.volts))
        let actual = try read()
        let rail = actual.rails[id - 1]
        guard actual.output == "Off", actual.tracking == "Independent",
              abs(rail.setV - settings.volts) < 0.0005, abs(rail.limitA - settings.amps) < 0.0005
        else { throw ScopeFailure("GPD-3303S settings differ. Check the front panel.") }
    }
}
