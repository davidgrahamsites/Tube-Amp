import Foundation

enum BenchChannel: Int, CaseIterable, Codable, Sendable {
    case one = 1, two
    var label: String { "CH\(rawValue)" }
    var suffix: String { self == .one ? "" : ":CH2" }
}

extension InstrumentPort {
    @discardableResult func identify(vendor: String, model: String) throws -> String {
        let fields = try query("*IDN?").uppercased().split(separator: ",", omittingEmptySubsequences: false)
            .map { $0.trimmingCharacters(in: .whitespaces) }
        guard fields.count >= 2, fields[0].hasPrefix(vendor), fields[1] == model else {
            throw ScopeFailure("Expected \(vendor) \(model). Check the selected device.")
        }
        return fields.count >= 4 ? fields[3] : ""
    }

    func number(_ command: String, unit: Character? = nil) throws -> Double {
        var raw = try query(command).uppercased()
        if let unit, raw.last == unit { raw.removeLast() }
        guard let value = Double(raw.trimmingCharacters(in: .whitespaces)), value.isFinite else {
            throw ScopeFailure("Invalid numeric reply to \(command). Check the front panel.")
        }
        return value
    }
}

// One connection per actor. No implicit reconnect, retry or write on close.
actor BenchDevice<Driver, Snapshot: Sendable> {
    private var driver: Driver?
    private let read: @Sendable (Driver) throws -> Snapshot
    init(read: @escaping @Sendable (Driver) throws -> Snapshot) { self.read = read }

    func connect(_ open: @Sendable () throws -> Driver) throws -> Snapshot {
        driver = nil
        let candidate = try open()
        let result = try read(candidate)
        driver = candidate
        return result
    }

    func perform(_ action: @Sendable (Driver) throws -> Void = { _ in }) throws -> Snapshot {
        guard let driver else { throw ScopeFailure("Connect the instrument first.") }
        do {
            try action(driver)
            return try read(driver)
        } catch {
            self.driver = nil
            throw error
        }
    }
    func disconnect() { driver = nil }
}

typealias RigolSession = BenchDevice<Rigol, [GeneratorReading]>
typealias InstekSession = BenchDevice<Instek, SupplyReading>
