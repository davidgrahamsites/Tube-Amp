import Foundation

/// The SDS1062CM writes the last plot column over the left edge of the menu.
/// Compare the header and five legends, excluding that edge and the bottom
/// measurement line in each slot. Live Vpp changes do not change F1's job.
enum ScopeMenuLayout {
    static let width = 60
    static let height = 215
    static let stride = width * 4
    static let header = 11
    static let row = 41

    // A hidden menu exposes a slice of the graticule. Require a lit header
    // and visible lettering in the selected slot, not just a valid bitmap.
    static func available(_ key: PanelKey, in pixels: Data?) -> Bool {
        guard key.needsMenu else { return true }
        guard let pixels, pixels.count == height * stride else { return false }
        return pixels.withUnsafeBytes { (p: UnsafeRawBufferPointer) in
            func lit(_ lines: Range<Int>, _ threshold: UInt8) -> Int {
                var count = 0
                for y in lines {
                    for x in 2..<(width - 2) {
                        let i = y * stride + x * 4
                        if max(p[i], p[i + 1], p[i + 2]) >= threshold { count += 1 }
                    }
                }
                return count
            }
            guard lit(0..<header, 78) > 300 else { return false }
            if let index = PanelKey.softKeys.firstIndex(of: key) {
                let top = header + index * row
                return lit((top + 2)..<(top + row - 2), 145) > 15
            }
            return lit(header..<height, 145) > 15
        }
    }

    static func sameLabels(_ a: Data?, _ b: Data?) -> Bool {
        match(a, b, includeValues: false)
    }

    // The Universal knob changes a value in the very area deliberately
    // excluded from page checks. Include it when inspecting a knob result.
    static func sameResult(for key: PanelKey, _ a: Data?, _ b: Data?) -> Bool {
        match(a, b, includeValues: key == .adjustLeft || key == .adjustRight)
    }

    private static func match(_ a: Data?, _ b: Data?, includeValues: Bool) -> Bool {
        guard let a, let b, a.count == height * stride, b.count == a.count else { return false }
        return a.withUnsafeBytes { (lhs: UnsafeRawBufferPointer) in
            b.withUnsafeBytes { (rhs: UnsafeRawBufferPointer) in
                for y in 0..<height where includeValues || y < header || (y - header) % row < 29 {
                    let range = (y * stride + 4)..<((y + 1) * stride)
                    if !lhs[range].elementsEqual(rhs[range]) { return false }
                }
                return true
            }
        }
    }
}
