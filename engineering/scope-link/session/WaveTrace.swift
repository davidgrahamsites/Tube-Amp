import Foundation

enum ViewMode: String, CaseIterable, Sendable {
    case screen = "Screen", ch1 = "Fast CH1", ch2 = "Fast CH2"
    var channel: UInt8? {
        switch self {
        case .screen: nil
        case .ch1: 1
        case .ch2: 2
        }
    }
}

struct TraceUnavailable: LocalizedError {
    let channel: UInt8
    let stopped: Bool
    var errorDescription: String? {
        stopped ? "Acquisition stopped. Showing Screen." : "CH\(channel) is off. Showing Screen."
    }
}

/// The status record is fetched separately. Use it for display labels only.
/// Fast CSV intentionally preserves the original bytes without a guessed timebase.
struct TraceScale: Sendable {
    let channel: UInt8
    let running: Bool
    let enabled: Bool
    let vertical: String
    let horizontal: String

    init(_ status: [UInt8], channel: UInt8) throws {
        guard status.count == 72, channel == 1 || channel == 2, status[0] == 0, status[1] == 0
        else { throw ScopeFailure("Invalid scope scale data.") }
        func label(_ index: Int, units: [UInt8: String]) -> String {
            let bits = status[index..<(index + 4)].reduce(UInt32(0)) { ($0 << 8) | UInt32($1) }
            let value = Float(bitPattern: bits)
            guard value.isFinite, value > 0, let unit = units[status[index + 4]] else { return "—" }
            return String(format: "%.5g", value) + " " + unit + "/div"
        }
        let offset = channel == 1 ? 12 : 32
        self.channel = channel
        running = status[4] != 2 && status[68] != 0
        enabled = status[offset] == 1
        vertical = label(offset + 4, units: [5: "µV", 6: "mV", 7: "V", 8: "kV"])
        horizontal = label(52, units: [0: "ps", 1: "ns", 2: "µs", 3: "ms", 4: "s"])
    }
}

struct WaveTrace: Sendable {
    let samples: [UInt8]
    let scale: TraceScale

    var csv: String {
        var result = "index,ch\(scale.channel)_raw_code\n"
        result.reserveCapacity(samples.count * 10)
        for (i, sample) in samples.enumerated() {
            result += "\(i),\(sample)\n"
        }
        return result
    }
}
