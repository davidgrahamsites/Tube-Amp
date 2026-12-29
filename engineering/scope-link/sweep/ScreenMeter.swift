import Foundation
import ImageIO

/// SDS1062CM, English MEASURE screen. Read the actual numeric fields, never the trigger
/// level, raw waveform extrema or requested generator setting. Row 1 is free for Vpp.
enum ScreenMeter {
    private struct Invalid: LocalizedError {
        let errorDescription: String?
        init(_ message: String) { errorDescription = message }
    }

    static func checkSetup(_ png: Data) throws {
        _ = try Display(png)
    }

    // The two-input diagnostic fits the digitizer samples. Verify the cyan
    // channel label, DC symbol and range independently of the MEASURE rows.
    static func checkInput2(_ png: Data, millivolts: Int = 50) throws {
        _ = try Display(png, input2Range: millivolts)
    }

    static func read(_ png: Data) throws -> (minMV: Double, maxMV: Double, hz: Double) {
        let lcd = try Display(png)
        let high = try lcd.value(at: 83, voltage: true)
        let low = try lcd.value(at: 124, voltage: true)
        let hz = try lcd.value(at: 206, voltage: false)
        guard low < 0, high > 0, hz > 0 else {
            throw Invalid("Check the CH1 signal and zero offset.")
        }
        return (low, high, hz)
    }

    // Column masks from the 5×7 LCD font. Top pixel first. Spaces separate glyphs.
    private static let glyphs: [UInt64: Character] = [
        0x3e4549513e:"0", 0x217f01:"1", 0x2143454931:"2", 0x2241494936:"3",
        0x0c14247f04:"4", 0x725151514e:"5", 0x3e49494906:"6", 0x4047485060:"7",
        0x3649494936:"8", 0x304949493e:"9", 0x080808:"-", 0x03:".",
        0x1f101f100f:"m", 0x7c0201027c:"V", 0x7f08142241:"k",
        0x7f0808087f:"H", 0x1113151911:"z"
    ]

    private struct Display {
        let pixels: [UInt8]
        init(_ data: Data, input2Range: Int? = nil) throws {
            guard let src = CGImageSourceCreateWithData(data as CFData, nil),
                  let image = CGImageSourceCreateImageAtIndex(src, 0, nil),
                  image.width == 320, image.height == 234,
                  let bitmap = CGContext(data: nil, width: 320, height: 234, bitsPerComponent: 8,
                                         bytesPerRow: 1280, space: CGColorSpaceCreateDeviceRGB(),
                                         bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
                  let memory = bitmap.data else {
                throw Invalid("A 320 × 234 Siglent screen is required.")
            }
            bitmap.draw(image, in: CGRect(x: 0, y: 0, width: 320, height: 234))
            pixels = Array(UnsafeBufferPointer(start: memory.assumingMemoryBound(to: UInt8.self),
                                               count: 1280 * 234))
            if let mv = input2Range {
                let ch2DC = [62,65,65,65,34,0,127,8,8,8,127,0,33,67,69,73,49,0,18,2,18,2,18,2,18]
                guard mv == 50 || mv == 100,
                      columns(76,217,25,7,cyan: true) == ch2DC,
                      try text(columns(105,217,31,7,cyan: true)) == (mv == 50 ? "50.0mV" : "100mV") else {
                    throw Invalid("Check CH2 DC coupling, 1× and vertical range.")
                }
            } else {
                try checkLabels()
            }
        }

        private func columns(_ x: Int, _ y: Int, _ width: Int, _ height: Int, cyan: Bool = false) -> [Int] {
            (x..<(x + width)).map { col in
                var bits = 0
                for row in y..<(y + height) {
                    let p = row * 1280 + col * 4
                    // Use cyan for CH2, yellow for CH1 and white for the menu.
                    let lit = cyan ? (pixels[p] < 130 && pixels[p+1] > 150 && pixels[p+2] > 150)
                                   : pixels[p] > 150 && pixels[p+1] > 150 && (col < 260 || pixels[p+2] > 150)
                    bits = bits * 2 + (lit ? 1 : 0)
                }
                return bits
            }
        }

        private func checkLabels() throws {
            let channel = [124,130,257,257,257,130,68,0,511,16,16,16,16,16,511,0,64,128,511]
            let vm = [384,112,12,3,12,112,384,0,127,32,64,64,63,32,64,64,63,0]
            let freq = [2044,1088,1088,1088,1024,0,508,128,256,0,248,292,292,292,232,0,248,260,260,136,511]
            guard columns(266,1,16,8) == [129,255,225,28,3,28,225,255,129,129,255,145,185,129,195,1],
                  [56,97,179].allSatisfy({ columns(281,$0,19,9) == channel }),
                  columns(276,70,28,9) == vm + [38,73,73,74,63,65,54,8,54,65],
                  columns(277,111,25,9) == vm + [383,0,127,32,64,64,63],
                  columns(280,193,21,11) == freq else {
                throw Invalid("Open MEASURE. Set CH1 rows 2, 3 and 5 to Vmax, Vmin and Freq.")
            }
            guard columns(3,217,23,7) == [62,65,65,65,34,0,127,8,8,8,127,0,33,127,1,0,18,2,18,2,18,2,18],
                  try text(columns(29,217,33,7)) == "50.0mV" else {
                throw Invalid("Set CH1 to DC, 1× and 50 mV/div.")
            }
        }

        private func text(_ row: [Int]) throws -> String {
            var result = ""
            for mask in row.split(separator: 0) {
                guard mask.count <= 5,
                      let character = glyphs[mask.reduce(UInt64(0), { $0 << 8 | UInt64($1) })] else {
                    throw Invalid("The Siglent display has a blank or unreadable value.")
                }
                result.append(character)
            }
            return result
        }

        func value(at y: Int, voltage: Bool) throws -> Double {
            let field = try text(columns(264,y,54,7))
            let unit = voltage ? "mV" : (field.hasSuffix("kHz") ? "kHz" : "Hz")
            let number = field.dropLast(unit.count)
            guard field.hasSuffix(unit), number.contains("."), let result = Double(number), result.isFinite else {
                throw Invalid("Check the Siglent MEASURE values and units.")
            }
            return result * (unit == "kHz" ? 1000 : 1)
        }
    }
}
