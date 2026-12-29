import Foundation

enum MixerLoad: String, Codable, CaseIterable {
    case parallel = "2 × 100 kΩ ±1%"
    case single = "49.9 kΩ ±0.1%"
    var limits: ClosedRange<Decimal> {
        if self == .parallel { return Decimal(495)/10...Decimal(505)/10 }
        return Decimal(498501)/10000...Decimal(499499)/10000
    }
    var rangeLabel: String { self == .parallel ? "49.5–50.5" : "49.8501–49.9499" }
    var part: String { self == .parallel ? "0.5 W each" : "RQ73C2A49K9BTD · 0.2 W" }
}

/// Use absolute error in the displayed unit. A touching pair of bounds is ambiguous.
struct ResistanceBand {
    let low: Decimal
    let high: Decimal

    init?(_ value: String, _ error: String?) {
        func parsed(_ s: String) -> Decimal? {
            let text = s.trimmingCharacters(in: .whitespacesAndNewlines)
            guard text.count <= 18, BenchRun.number(text) != nil else { return nil }
            return Decimal(string: text, locale: Locale(identifier: "en_US_POSIX"))
        }
        guard let x = parsed(value), let u = parsed(error ?? ""), x > u, u > 0 else { return nil }
        low = x - u
        high = x + u
    }
}

enum ReadingLimit: String {
    case p1, p2, load
}

extension BenchRun {
    var load: MixerLoad {
        get { fittedLoad ?? .parallel }
        set { fittedLoad = newValue; loadChecked = false }
    }
    var end: String? {
        guard let a = ResistanceBand(p1, bounds?[ReadingLimit.p1.rawValue]),
              let b = ResistanceBand(p2, bounds?[ReadingLimit.p2.rawValue]) else { return nil }
        if a.high < b.low { return "P1" }
        if b.high < a.low { return "P2" }
        return nil
    }
    var pairInRange: Bool {
        guard let r = ResistanceBand(pair, bounds?[ReadingLimit.load.rawValue]) else { return false }
        return load.limits.contains(r.low) && load.limits.contains(r.high)
    }
    func rmsError(_ stage: BenchStep) -> Double? {
        guard let v = rms(stage), let error = Self.number(bounds?[stage.key] ?? "") else { return nil }
        let u = error / method.factor
        return u > 0 && u < v ? u : nil
    }
    var levelIssue: String? {
        guard let a = rms(.before), let b = rms(.after), let ua = rmsError(.before),
              let ub = rmsError(.after), rmsError(.output) != nil else {
            return "Enter a positive error limit below each reading. Check the instrument range at 1 kHz."
        }
        let epsilon = 1e-10
        guard abs(b - a) <= ua + ub + epsilon else {
            return "Repeat the test. The input change exceeds the two error limits combined."
        }
        guard abs(a - 100) <= ua + epsilon, abs(b - 100) <= ub + epsilon else {
            return "Repeat the test. Both input ranges must include 100 mV RMS."
        }
        return nil
    }
    var gainBounds: ClosedRange<Double>? {
        guard gain != nil, levelIssue == nil, let a = rms(.before), let b = rms(.after),
              let y = rms(.output), let ua = rmsError(.before), let ub = rmsError(.after),
              let uy = rmsError(.output) else { return nil }
        let low = 1000 * (y - uy) / max(a + ua, b + ub)
        let high = 1000 * (y + uy) / min(a - ua, b - ub)
        guard low.isFinite, high.isFinite, low > 0, low <= high else { return nil }
        return low...high
    }
    mutating func setLimit(_ key: String, _ input: String) {
        if bounds == nil { bounds = [:] }
        bounds?[key] = input
        clean = false
    }
}
