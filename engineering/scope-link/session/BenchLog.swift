import Foundation

private struct TraceReading: Encodable {
    let channel: UInt8
    let vertical: String
    let horizontal: String
    let samples: Int
    let rawMin: UInt8
    let rawMax: UInt8
}

private struct BenchLine<Reading: Encodable>: Encodable {
    let timeUTC: String
    let iteration: Int
    let instrument: String
    let reading: Reading
}

struct BenchLog: Sendable {
    let echo: Bool
    let folder: URL?
    let file: FileHandle?
    init(_ folder: URL?, echo: Bool = true) throws {
        self.echo = echo
        self.folder = folder
        guard let folder else { file = nil; return }
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        let path = folder.appendingPathComponent("readings.jsonl")
        try Data().write(to: path, options: .withoutOverwriting)
        file = try FileHandle(forWritingTo: path)
    }

    func append<T: Encodable>(_ reading: T, instrument: String, index: Int) throws {
        let line = BenchLine(timeUTC: Date.now.ISO8601Format(Date.ISO8601FormatStyle(includingFractionalSeconds: true)),
                             iteration: index, instrument: instrument, reading: reading)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        let data = try encoder.encode(line) + Data([10])
        try file?.write(contentsOf: data)
        if echo { try FileHandle.standardOutput.write(contentsOf: data) }
    }

    func trace(_ trace: WaveTrace, index: Int) throws {
        let reading = TraceReading(channel: trace.scale.channel, vertical: trace.scale.vertical,
            horizontal: trace.scale.horizontal, samples: trace.samples.count,
            rawMin: trace.samples.min()!, rawMax: trace.samples.max()!)
        try append(reading, instrument: "Siglent trace", index: index)
        if let directory = folder {
            let dest = directory.appendingPathComponent("CH\(trace.scale.channel)-\(index).csv")
            try Data(trace.csv.utf8).write(to: dest, options: .withoutOverwriting)
        }
    }
}
