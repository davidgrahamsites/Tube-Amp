import Foundation

/// Freeze the last complete Live frame without requesting a new USB transfer.
struct BenchCapture: Codable, Equatable, Sendable {
    private enum Format: String, Codable, Sendable { case png, bmp, jpg, csv }

    let date: Date
    let summary: String
    private let format: Format
    private let bytes: Data

    var fileExtension: String { format.rawValue }

    // Keep one byte per sample in the worksheet. Expand to CSV only on export.
    var fileData: Data {
        guard format == .csv else { return bytes }
        var csv = "index,ch1_raw_code\n"
        csv.reserveCapacity(bytes.count * 10)
        for (index, code) in bytes.enumerated() {
            csv += "\(index),\(code)\n"
        }
        return Data(csv.utf8)
    }

    @MainActor
    static func take(from feed: LiveFeed) -> BenchCapture? {
        guard feed.fresh(), !feed.panelBusy, let scope = feed.identity,
              let date = feed.receivedDate, feed.frameNumber > 0 else { return nil }
        let receipt = date.ISO8601Format(.init(includingFractionalSeconds: true))
        let source = "\(scope.label) · USB frame \(feed.frameNumber) · received \(receipt)"
        switch feed.mode {
        case .screen:
            guard let image = feed.capture, let format = Format(rawValue: image.fileExtension),
                  format != .csv else { return nil }
            return BenchCapture(date: date, summary: "\(source) · Screen · original image",
                                format: format, bytes: image.bytes)
        case .ch1:
            // A separate menu image may be present. Its timestamp belongs only to the menu.
            guard let trace = feed.trace, trace.scale.channel == 1,
                  trace.scale.running, trace.scale.enabled, trace.samples.count > 1 else { return nil }
            let labels = "\(trace.scale.vertical) · \(trace.scale.horizontal)"
            let details = "Fast CH1 · \(trace.samples.count) raw codes · display labels only · \(labels)"
            return BenchCapture(date: date, summary: "\(source) · \(details)",
                                format: .csv, bytes: Data(trace.samples))
        case .ch2:
            return nil
        }
    }
}
