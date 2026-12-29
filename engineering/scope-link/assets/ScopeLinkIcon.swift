import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let output = CommandLine.arguments.dropFirst().first ?? "ScopeLink.iconset"
let fm = FileManager.default
try fm.createDirectory(atPath: output, withIntermediateDirectories: true)

let sizes: [(String, Int)] = [
    ("icon_16x16.png", 16), ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32), ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128), ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256), ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512), ("icon_512x512@2x.png", 1024)
]

func color(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1) -> CGColor {
    CGColor(red: r, green: g, blue: b, alpha: a)
}

func drawIcon(size: Int) -> CGImage? {
    let s = CGFloat(size)
    guard let space = CGColorSpace(name: CGColorSpace.sRGB),
          let ctx = CGContext(data: nil, width: size, height: size,
                              bitsPerComponent: 8, bytesPerRow: size * 4,
                              space: space, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { return nil }

    ctx.setAllowsAntialiasing(true)
    ctx.setShouldAntialias(true)
    let margin = s * 0.045
    let outer = CGRect(x: margin, y: margin, width: s - 2 * margin, height: s - 2 * margin)
    let radius = s * 0.215

    ctx.setFillColor(color(0.018, 0.035, 0.085))
    ctx.fillPath(using: .winding)
    ctx.addPath(CGPath(roundedRect: outer, cornerWidth: radius, cornerHeight: radius, transform: nil))
    ctx.fillPath()

    let bezel = outer.insetBy(dx: s * 0.052, dy: s * 0.052)
    ctx.setFillColor(color(0.055, 0.095, 0.165))
    ctx.addPath(CGPath(roundedRect: bezel, cornerWidth: radius * 0.72, cornerHeight: radius * 0.72, transform: nil))
    ctx.fillPath()

    let screen = CGRect(x: s * 0.155, y: s * 0.205, width: s * 0.69, height: s * 0.50)
    ctx.setFillColor(color(0.010, 0.024, 0.060))
    ctx.addPath(CGPath(roundedRect: screen, cornerWidth: s * 0.045, cornerHeight: s * 0.045, transform: nil))
    ctx.fillPath()
    ctx.setStrokeColor(color(0.055, 0.42, 0.47, 0.85))
    ctx.setLineWidth(max(1, s * 0.008))
    ctx.addPath(CGPath(roundedRect: screen, cornerWidth: s * 0.045, cornerHeight: s * 0.045, transform: nil))
    ctx.strokePath()

    ctx.saveGState()
    ctx.addPath(CGPath(rect: screen, transform: nil))
    ctx.clip()
    ctx.setStrokeColor(color(0.12, 0.26, 0.30, 0.52))
    ctx.setLineWidth(max(0.5, s * 0.004))
    for i in 1..<10 {
        let x = screen.minX + screen.width * CGFloat(i) / 10
        ctx.move(to: CGPoint(x: x, y: screen.minY)); ctx.addLine(to: CGPoint(x: x, y: screen.maxY))
    }
    for i in 1..<8 {
        let y = screen.minY + screen.height * CGFloat(i) / 8
        ctx.move(to: CGPoint(x: screen.minX, y: y)); ctx.addLine(to: CGPoint(x: screen.maxX, y: y))
    }
    ctx.strokePath()

    ctx.setStrokeColor(color(1.0, 0.64, 0.16))
    ctx.setLineWidth(max(1.3, s * 0.018))
    ctx.setLineCap(.round)
    ctx.setLineJoin(.round)
    let mid = screen.midY
    let amp = screen.height * 0.30
    let cycles: CGFloat = 1.35
    let steps = max(80, size * 2)
    for i in 0...steps {
        let t = CGFloat(i) / CGFloat(steps)
        let x = screen.minX + t * screen.width
        let y = mid + amp * sin(t * cycles * 2 * .pi)
        if i == 0 { ctx.move(to: CGPoint(x: x, y: y)) }
        else { ctx.addLine(to: CGPoint(x: x, y: y)) }
    }
    ctx.strokePath()
    ctx.restoreGState()

    // Teal control strip and amber channel indicator.
    ctx.setFillColor(color(0.06, 0.42, 0.47))
    ctx.fill(CGRect(x: s * 0.20, y: s * 0.145, width: s * 0.18, height: s * 0.018))
    ctx.setFillColor(color(1.0, 0.64, 0.16))
    ctx.fillEllipse(in: CGRect(x: s * 0.72, y: s * 0.133, width: s * 0.034, height: s * 0.034))

    // Lower controls: two teal knobs and a warm trigger mark.
    for x in [CGFloat(0.28), CGFloat(0.52)] {
        ctx.setFillColor(color(0.08, 0.24, 0.30))
        ctx.fillEllipse(in: CGRect(x: s * x, y: s * 0.785, width: s * 0.105, height: s * 0.105))
        ctx.setStrokeColor(color(0.10, 0.56, 0.60))
        ctx.setLineWidth(max(1, s * 0.009))
        ctx.strokeEllipse(in: CGRect(x: s * x, y: s * 0.785, width: s * 0.105, height: s * 0.105))
        ctx.setStrokeColor(color(0.75, 0.93, 0.88))
        ctx.setLineWidth(max(1, s * 0.008))
        ctx.move(to: CGPoint(x: s * (x + 0.0525), y: s * 0.802))
        ctx.addLine(to: CGPoint(x: s * (x + 0.0525), y: s * 0.832))
        ctx.strokePath()
    }
    ctx.setStrokeColor(color(1.0, 0.64, 0.16))
    ctx.setLineWidth(max(1, s * 0.010))
    ctx.move(to: CGPoint(x: s * 0.69, y: s * 0.837)); ctx.addLine(to: CGPoint(x: s * 0.79, y: s * 0.837)); ctx.strokePath()
    ctx.setFillColor(color(0.93, 0.96, 0.94, 0.92))
    ctx.fillEllipse(in: CGRect(x: s * 0.805, y: s * 0.815, width: s * 0.045, height: s * 0.045))

    return ctx.makeImage()
}

for (name, size) in sizes {
    guard let image = drawIcon(size: size),
          let destination = CGImageDestinationCreateWithURL(URL(fileURLWithPath: (output as NSString).appendingPathComponent(name)) as CFURL,
                                                            UTType.png.identifier as CFString, 1, nil)
    else { fatalError("Could not render \(name)") }
    CGImageDestinationAddImage(destination, image, nil)
    guard CGImageDestinationFinalize(destination) else { fatalError("Could not save \(name)") }
}
