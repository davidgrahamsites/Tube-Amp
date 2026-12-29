import Foundation
import ImageIO

struct ScopeFailure: LocalizedError {
    let message: String
    var errorDescription: String? { message }

    init(_ message: String) {
        self.message = message
    }
}

struct DisplayCapture: Sendable {
    let bytes: Data
    let fileExtension: String
    // Only the right-hand soft-key column, excluding the changing trace and footer.
    let menuPixels: Data?

    init(reply: Data) throws {
        // Accept a bare image or an IEEE 488.2 definite length block.
        var image = reply
        if reply.first == 35, reply.count >= 2 {
            let digits = Int(reply[1]) - 48
            guard (1...9).contains(digits), reply.count >= 2 + digits,
                  let lengthText = String(data: reply[2..<(2 + digits)], encoding: .ascii),
                  let length = Int(lengthText), length > 0, length <= reply.count - 2 - digits
            else { throw ScopeFailure("The scope returned an invalid binary block.") }
            image = reply.subdata(in: (2 + digits)..<(2 + digits + length))
        }

        guard let source = CGImageSourceCreateWithData(image as CFData, nil),
              let type = CGImageSourceGetType(source) as String?,
              let properties = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width = properties[kCGImagePropertyPixelWidth] as? Int,
              let height = properties[kCGImagePropertyPixelHeight] as? Int,
              (1...4096).contains(width), (1...4096).contains(height),
              let pixels = CGImageSourceCreateImageAtIndex(source, 0, nil)
        else {
            throw ScopeFailure("The scope returned no supported image. Display capture may differ on this firmware.")
        }
        switch type {
        case "com.microsoft.bmp": fileExtension = "bmp"
        case "public.png": fileExtension = "png"
        case "public.jpeg": fileExtension = "jpg"
        default: throw ScopeFailure("The scope returned an unsupported image type.")
        }
        bytes = image
        menuPixels = Self.menuColumn(pixels)
    }

    private static func menuColumn(_ image: CGImage) -> Data? {
        guard image.width == 320, image.height == 234,
              let strip = image.cropping(to: CGRect(x: 260, y: 0, width: 60, height: 215)),
              let context = CGContext(data: nil, width: 60, height: 215, bitsPerComponent: 8,
                                      bytesPerRow: 240, space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
              let pixels = context.data else { return nil }
        context.draw(strip, in: CGRect(x: 0, y: 0, width: 60, height: 215))
        return Data(bytes: pixels, count: 240 * 215)
    }
}

struct ScopeIdentity: Equatable, Sendable {
    let label: String
    let serial: Data
    let hasPanel: Bool
}

protocol Instrument: Actor {
    func scan() -> String
    func connect() throws -> ScopeIdentity
    func capture() throws -> DisplayCapture
    func trace(channel: UInt8) async throws -> WaveTrace
    func press(_ key: PanelKey) throws
    func disconnect()
}

actor ScopeSession: Instrument {
    private final class Connection {
        let handle: OpaquePointer

        init(_ handle: OpaquePointer) {
            self.handle = handle
        }

        deinit { scope_usb_close(handle) }
    }

    private var device: Connection?
    private var scales: TraceScale?
    private var nextScale = ContinuousClock.now

    func scan() -> String {
        var report = [CChar](repeating: 0, count: 4096)
        _ = scope_usb_scan(&report, report.count)
        let ports = InstekPort.available
        let serial = ports.isEmpty ? "No USB serial ports found." : ports.joined(separator: "\n")
        return Self.text(report) + "\nUSB serial candidates · verify the Instek port\n" + serial
    }

    func connect() throws -> ScopeIdentity {
        try Task.checkCancellation()
        disconnect()
        var error = [CChar](repeating: 0, count: 512)
        guard let handle = scope_usb_open(&error, error.count) else {
            throw ScopeFailure(Self.text(error))
        }
        device = Connection(handle)
        do {
            let reply = try query("*IDN?", capacity: 4096)
            guard let identity = String(data: reply, encoding: .ascii)?
                .trimmingCharacters(in: .whitespacesAndNewlines.union(.controlCharacters)),
                identity.localizedCaseInsensitiveContains("SIGLENT")
            else { throw ScopeFailure("The instrument did not return a Siglent identification.") }
            var size = 0
            let serial = scope_usb_serial(handle, &size).map { Data(bytes: $0, count: size) } ?? Data()
            return ScopeIdentity(label: identity, serial: serial, hasPanel: scope_usb_has_panel(handle) != 0)
        } catch {
            disconnect()
            throw error
        }
    }

    func capture() throws -> DisplayCapture {
        try Task.checkCancellation()
        scales = nil
        return try DisplayCapture(reply: query("SCDP", capacity: 4 * 1024 * 1024))
    }

    func press(_ key: PanelKey) throws {
        try Task.checkCancellation()
        scales = nil
        guard let device else { throw ScopeFailure("Reconnect the scope.") }
        var error = [CChar](repeating: 0, count: 512)
        guard scope_usb_press(device.handle, key.rawValue, &error, error.count) != 0 else {
            throw ScopeFailure(Self.text(error))
        }
    }

    func trace(channel: UInt8) async throws -> WaveTrace {
        try Task.checkCancellation()
        guard let device else { throw ScopeFailure("Reconnect the scope.") }
        var error = [CChar](repeating: 0, count: 512)
        if scales?.channel != channel || ContinuousClock.now >= nextScale {
            var status = [UInt8](repeating: 0, count: 72)
            guard scope_usb_scales(device.handle, &status, status.count, &error, error.count) == 72
            else { throw ScopeFailure(Self.text(error)) }
            scales = try TraceScale(status, channel: channel)
            nextScale = .now + .milliseconds(750)
        }
        guard let scales else { throw ScopeFailure("No trace scale.") }
        guard scales.running, scales.enabled else { throw TraceUnavailable(channel: channel, stopped: !scales.running) }
        try Task.checkCancellation()
        var raw = [UInt8](repeating: 0, count: 32768)
        var n = scope_usb_trace(device.handle, channel, &raw, raw.count, &error, error.count)
        // The 1062CM can continue returning complete, empty replies for
        // nearly a second after a position change. Retry only the read.
        for delay in [90, 180, 340, 600] where n == scope_usb_trace_pending {
            try await Task.sleep(for: .milliseconds(delay))
            try Task.checkCancellation()
            guard self.device === device else { throw CancellationError() }
            n = scope_usb_trace(device.handle, channel, &raw, raw.count, &error, error.count)
        }
        guard n > 1, n <= raw.count else { throw ScopeFailure(Self.text(error)) }
        raw.removeLast(raw.count - Int(n))
        return WaveTrace(samples: raw, scale: scales)
    }

    func disconnect() {
        scales = nil
        device = nil
    }

    private func query(_ command: String, capacity: Int) throws -> Data {
        guard let device else { throw ScopeFailure("Connect a scope first.") }
        var response = [UInt8](repeating: 0, count: capacity)
        var error = [CChar](repeating: 0, count: 512)
        let count = scope_usb_query(device.handle, command, &response, capacity, &error, error.count)
        guard count > 0, count <= capacity else {
            let details = Self.text(error)
            throw ScopeFailure(details.isEmpty ? "The scope returned no data." : details)
        }
        return Data(response.prefix(Int(count)))
    }

    private static func text(_ characters: [CChar]) -> String {
        String(decoding: characters.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self)
    }
}
