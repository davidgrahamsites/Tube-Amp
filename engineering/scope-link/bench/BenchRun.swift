import Foundation

enum BenchStep: Int, CaseIterable, Codable, Identifiable {
    case windings, load, before, output, after, review, response, powered, mute
    var id: Int { rawValue }
    var name: String {
        switch self {
        case .windings: "Winding resistance"
        case .load: "Mixer load"
        case .before: "Input · 8 Ω to 0"
        case .output: "Output · P to B"
        case .after: "Repeat input"
        case .review: "Gain and drift"
        case .response: "Three-load response"
        case .powered: "Powered sweep · hold"
        case .mute: "Mute timers A and B"
        }
    }
    var point: Bool { self == .before || self == .output || self == .after }
    var key: String { String(rawValue) }
    var next: BenchStep? { BenchStep(rawValue: rawValue + 1) }
    var previous: BenchStep? { BenchStep(rawValue: rawValue - 1) }
}

enum ReadingMethod: String, CaseIterable, Codable {
    case scopeRMS = "Scope · RMS"
    case scopePP = "Scope · peak to peak"
    case meter = "Battery meter · RMS"
    var factor: Double { self == .scopePP ? 2 * sqrt(2.0) : 1 }
    func unit(for step: BenchStep) -> String {
        (step == .output ? "V" : "mV") + (self == .scopePP ? " pp" : " RMS")
    }
}

struct GainResult {
    let first: Double
    let repeatGain: Double
    let changeMV: Double
    let changePercent: Double
}

struct BenchRun: Codable, Equatable {
    var sample = ""
    var temperature = ""
    // Optional keys keep existing saved readings available for export.
    var bounds: [String: String]?
    var fittedLoad: MixerLoad?
    var p1 = ""
    var p2 = ""
    var pair = ""
    var cap = ""
    var identified = false
    var loadChecked = false
    var setupChecked = false
    var instrument = ""
    var method = ReadingMethod.scopeRMS
    var values: [String: String] = [:]
    var frames: [String: BenchCapture] = [:]
    var clean = false
    var notes = ""
    var responseNotes: [String: String] = [:]
    var poweredNotes = ""
    var timerA = ""
    var timerB = ""
    var muteNotes = ""
    static let levels = [BenchStep.before, .output, .after]
    static let frequencies = ["20", "82.4", "440", "1000", "5000", "10000", "20000"]
    static let loads = ["Mixer", "Light", "Heavy"]
    static func number(_ text: String) -> Double? {
        let digits = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !digits.isEmpty, digits.allSatisfy({ $0.isASCII && ($0.isNumber || $0 == ".") }),
              let n = Double(digits), n.isFinite, n > 0 else { return nil }
        return n
    }
    static func format(_ n: Double) -> String { String(format: "%.5g", n) }
    var identifiedEnd: Bool {
        !sample.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && identified && end != nil
    }
    var loadReady: Bool {
        identifiedEnd && pairInRange && loadChecked && !cap.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
    var ready: Bool {
        loadReady && setupChecked && !instrument.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
    var started: Bool { !frames.isEmpty || values.values.contains { !$0.isEmpty } }
    func rms(_ step: BenchStep) -> Double? {
        guard step.point, let value = Self.number(values[step.key] ?? "") else { return nil }
        return value / method.factor
    }
    var gain: GainResult? {
        guard ready, clean, let a = rms(.before), let out = rms(.output), let b = rms(.after) else { return nil }
        let x = out * 1000 / a, y = out * 1000 / b, drift = b - a, percent = 100 * drift / a
        guard [x,y,drift,percent].allSatisfy(\.isFinite) else { return nil }
        return GainResult(first: x, repeatGain: y, changeMV: drift, changePercent: percent)
    }
    func mayRecord(_ step: BenchStep) -> Bool {
        guard ready else { return false }
        switch step {
        case .before: return true
        case .output: return rms(.before) != nil
        case .after: return rms(.before) != nil && rms(.output) != nil
        default: return false
        }
    }
    mutating func clearLevels() {
        frames.removeAll()
        values.removeAll()
        for step in Self.levels { bounds?[step.key] = nil }
        clean = false
        setupChecked = false
    }
}
