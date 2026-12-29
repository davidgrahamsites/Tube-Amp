import Foundation

/// One bounded, local draft. Never record a stream or overwrite an unreadable draft.
struct BenchStore {
    let file: URL
    static var local: Self {
        Self(file: URL.applicationSupportDirectory.appending(path: "Scope Link/T05-v1.json"))
    }

    func read() throws -> BenchRun {
        guard FileManager.default.fileExists(atPath: file.path) else { return BenchRun() }
        return try JSONDecoder().decode(BenchRun.self, from: Data(contentsOf: file))
    }
    func write(_ run: BenchRun) throws {
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try JSONEncoder().encode(run).write(to: file, options: .atomic)
    }

    static func export(_ run: BenchRun, to parent: URL, at date: Date = .now) throws -> URL {
        let name = "T05-" + date.ISO8601Format().replacingOccurrences(of: ":", with: "-")
        let folder = parent.appending(path: name, directoryHint: .isDirectory)
        let fm = FileManager.default
        try fm.createDirectory(at: folder, withIntermediateDirectories: false)
        do {
            try run.report(at: date).write(to: folder.appending(path: "Readings.txt"), atomically: true, encoding: .utf8)
            for point in BenchRun.levels {
                guard let frame = run.frames[point.key] else { continue }
                let url = folder.appending(path: point.fileStem).appendingPathExtension(frame.fileExtension)
                try frame.fileData.write(to: url, options: .atomic)
            }
            return folder
        } catch {
            try? fm.removeItem(at: folder)
            throw error
        }
    }
}
