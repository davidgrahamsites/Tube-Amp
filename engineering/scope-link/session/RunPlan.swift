import Foundation

struct SignalPlan: Codable, Sendable {
    let channel: BenchChannel
    let wave: RigolWave
    let frequenciesHz: [Double]
    let vpp: Double
    let highZ: Bool
    var tones: [ToneSettings] { frequenciesHz.map { ToneSettings(wave: wave, hz: $0, vpp: vpp, highZ: highZ) } }
}

struct PowerPlan: Codable, Sendable {
    let ch1: RailSettings
    let ch2: RailSettings
    let includeFixedCH3: Bool

    func validate() throws {
        guard includeFixedCH3 else { throw ScopeFailure("The Instek master switch also enables fixed CH3.") }
        guard ch1.valid && ch2.valid else { throw ScopeFailure("Set both channels. Use 0–30 V and 0–3 A with up to three decimals.") }
    }
}

struct RunPlan: Codable, Sendable {
    let signal: SignalPlan?
    let supply: PowerPlan?
    let scopeChannel: BenchChannel?
    let readingsPerStep: Int
    let settleMS: Int
    let intervalMS: Int

    var monitorRigol: Bool? = nil
    var monitorInstek: Bool? = nil
    var usesInstek: Bool { supply != nil || monitorInstek == true }
    var usesRigol: Bool { signal != nil || monitorRigol == true }
    var steps: Int { signal?.frequenciesHz.count ?? 1 }
    var total: Int { steps * readingsPerStep }
    var active: Bool { signal != nil || supply != nil }

    func validate() throws {
        guard usesInstek || usesRigol || scopeChannel != nil else { throw ScopeFailure("Select at least one instrument.") }
        guard (1...100).contains(steps), (1...1000).contains(readingsPerStep), total <= 1000,
              (0...60000).contains(settleMS), (100...60000).contains(intervalMS) else {
            throw ScopeFailure("Use 1–100 steps, up to 1000 readings, 0–60000 ms settling and 100–60000 ms between readings.")
        }
        if let signal, !signal.tones.allSatisfy(\.valid) { throw ScopeFailure("Use 1–100000 Hz and 0.02–3 Vpp.") }
        try supply?.validate()
    }

    var summary: String {
        var lines = [String]()
        if let s = signal {
            lines.append("Rigol \(s.channel.label) · \(s.wave.rawValue) · \(s.vpp) Vpp · \(s.highZ ? "High Z" : "50 Ω") · 0 V offset")
            lines.append(s.frequenciesHz.map { String($0) }.joined(separator: ", ") + " Hz")
        }
        if let p = supply {
            lines.append("Instek CH1 · \(p.ch1.volts) V / \(p.ch1.amps) A")
            lines.append("Instek CH2 · \(p.ch2.volts) V / \(p.ch2.amps) A")
            lines.append("Master ON includes fixed CH3 at the panel setting.")
        }
        if usesRigol && signal == nil { lines.append("Rigol · record settings only") }
        if usesInstek && supply == nil { lines.append("Instek · record meters only") }
        if let ch = scopeChannel { lines.append("Siglent \(ch.label) · raw trace CSV") }
        lines.append("\(steps) steps × \(readingsPerStep) readings · settle \(settleMS) ms · pause \(intervalMS) ms")
        return lines.joined(separator: "\n")
    }
}
