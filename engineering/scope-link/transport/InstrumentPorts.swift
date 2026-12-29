import Foundation

protocol InstrumentPort: AnyObject {
    func query(_ command: String) throws -> String
    func send(_ command: String) throws
}

private func decodeMessage(_ bytes: [UInt8], count: Int, error: [CChar]) throws -> String {
    guard count >= 0 else {
        throw ScopeFailure(String(decoding: error.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self))
    }
    guard let text = String(bytes: bytes.prefix(count), encoding: .ascii) else {
        throw ScopeFailure("The instrument returned non-ASCII data.")
    }
    return text.trimmingCharacters(in: .whitespacesAndNewlines.union(.controlCharacters))
}

final class RigolPort: InstrumentPort {
    private let handle: OpaquePointer

    init() throws {
        var error = [CChar](repeating: 0, count: 512)
        guard let device = rigol_usb_open(&error, error.count) else {
            throw ScopeFailure(String(decoding: error.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self))
        }
        handle = device
    }

    deinit { scope_usb_close(handle) }

    func query(_ command: String) throws -> String { try exchange(command, capacity: 1024) }
    func send(_ command: String) throws { _ = try exchange(command, capacity: 0) }

    private func exchange(_ command: String, capacity: Int) throws -> String {
        var data = [UInt8](repeating: 0, count: capacity)
        var error = [CChar](repeating: 0, count: 512)
        let count = rigol_usb_exchange(handle, command, &data, capacity, &error, error.count)
        return try decodeMessage(data, count: Int(count), error: error)
    }
}

final class InstekPort: InstrumentPort {
    private let fd: Int32
    private let path: String
    private let resumeLocal: Bool
    private static let knownPort = "VerifiedInstekFTDI"
    private var firstQuery = true

    static var available: [String] {
        let paths = (try? FileManager.default.contentsOfDirectory(atPath: "/dev")) ?? []
        return paths.filter {
            let name = $0.lowercased()
            return name.hasPrefix("cu.") && ["usb", "pl2303", "slab", "gpd", "instek"].contains(where: name.contains)
        }.map { "/dev/" + $0 }.sorted()
    }

    init(path: String, resumeLocal: Bool = true) throws {
        self.path = path
        self.resumeLocal = resumeLocal
        guard Self.available.contains(path) else {
            throw ScopeFailure("Select the Instek USB serial port. Check its rear USB cable.")
        }
        var error = [CChar](repeating: 0, count: 512)
        fd = supply_port_open(path, &error, error.count)
        guard fd >= 0 else {
            throw ScopeFailure(String(decoding: error.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self))
        }
    }

    deinit { supply_port_close(fd) }

    func query(_ command: String) throws -> String {
        defer { firstQuery = false }
        guard firstQuery, command == "*IDN?" else { return try exchange(command, capacity: 256) }
        // A local-mode V2.11 can ignore *IDN?. Only resume a previously verified
        // USB serial ID on a new connection, never in a monitor or during a run.
        let id: String
        do { id = try exchange(command, capacity: 256) }
        catch {
            guard resumeLocal, path.hasPrefix("/dev/cu.usbserial-"),
                  UserDefaults.standard.string(forKey: Self.knownPort) == path,
                  error.localizedDescription.contains("Incomplete Instek reply") else { throw error }
            try send("REMOTE")
            id = try exchange(command, capacity: 256)
        }
        if path.hasPrefix("/dev/cu.usbserial-"), id.uppercased().hasPrefix("GW INSTEK,GPD-3303S,") {
            UserDefaults.standard.set(path, forKey: Self.knownPort)
        }
        return id
    }
    func send(_ command: String) throws { _ = try exchange(command, capacity: 0) }

    private func exchange(_ command: String, capacity: Int) throws -> String {
        var data = [CChar](repeating: 0, count: capacity)
        var error = [CChar](repeating: 0, count: 512)
        let wait: Int32 = switch command {
        case "STATUS?": 410
        case "*IDN?": 320
        case "REMOTE": 500
        default: 90
        }
        let n = supply_port_exchange(fd, command, wait, &data, capacity, &error, error.count)
        return try decodeMessage(data.map(UInt8.init(bitPattern:)), count: Int(n), error: error)
    }
}
