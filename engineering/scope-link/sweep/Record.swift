import Foundation
import ImageIO

struct Record: Sendable {
    let folder: URL
    private let file: FileHandle?
    init(_ path: String, saveLog: Bool = false) throws {
        folder = URL(fileURLWithPath: path, isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        if saveLog {
            let path = folder.deletingLastPathComponent().appendingPathComponent("readings.log")
            try Data().write(to: path, options: .withoutOverwriting)
            file = try FileHandle(forWritingTo: path)
        } else { file = nil }
    }
    func note(_ message: String) {
        let stamp = Date().ISO8601Format(.init(includingFractionalSeconds: true))
        try? (file ?? .standardOutput).write(contentsOf: Data("\(stamp) \(message)\n".utf8))
    }
    func save(_ name: String, _ data: Data) throws {
        try data.write(to: folder.appendingPathComponent(name), options: .withoutOverwriting)
    }
    func generator(_ name: String, _ reading: [GeneratorReading]) throws {
        try save(name + ".json", JSONEncoder().encode(reading))
        note("\(name) CH\(reading[0].channel) \(reading[0].frequencyHz) Hz, \(reading[0].amplitude) Vpp, \(reading[0].outputOn ? "ON" : "OFF")")
    }
    @discardableResult func screen(_ name: String, scope s: ScopeSession) async throws -> Data {
        let data = try await screenData(scope: s)
        try save(name + ".png", data)
        note(name + ".png")
        return data
    }

    func screenData(scope s: ScopeSession) async throws -> Data {
        let frame: DisplayCapture
        do { frame = try await s.capture() }
        catch let error as ScopeFailure {
            note("Retry screen read. \(error.message)")
            try await Task.sleep(for: .milliseconds(940))
            let id = try await s.connect()
            guard id.hasPanel else { throw error }
            frame = try await s.capture()
        }
        let png = NSMutableData()
        guard let source = CGImageSourceCreateWithData(frame.bytes as CFData, nil),
              let pixels = CGImageSourceCreateImageAtIndex(source, 0, nil),
              let dest = CGImageDestinationCreateWithData(png, "public.png" as CFString, 1, nil)
        else { throw ScopeFailure("Scope image error.") }
        CGImageDestinationAddImage(dest, pixels, nil)
        guard CGImageDestinationFinalize(dest) else { throw ScopeFailure("PNG save error.") }
        return png as Data
    }
}
