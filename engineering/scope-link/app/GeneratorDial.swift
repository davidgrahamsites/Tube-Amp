import SwiftUI

struct GeneratorDial: View {
    enum Scale {
        case linear
        case logarithmic
    }

    let label: String
    let unit: String
    @Binding var value: Double
    let range: ClosedRange<Double>
    let step: Double
    var scale = Scale.linear

    @State private var draft = ""
    @State private var editBaseline = ""
    @State private var dragStart: Double?
    @FocusState private var editing: Bool

    private var format: FloatingPointFormatStyle<Double> {
        let digits = (0...6).first { digits in
            let scaled = step * pow(10, Double(digits))
            return abs(scaled - scaled.rounded()) < 0.00000001
        } ?? 6
        return .number.precision(.fractionLength(0...digits)).grouping(.never)
    }

    private var displayedValue: String { value.formatted(format) }

    private var usesLogarithm: Bool { scale == .logarithmic && range.lowerBound > 0 }

    private func dialPosition(_ value: Double) -> Double {
        guard range.upperBound > range.lowerBound else { return 0 }
        let value = min(range.upperBound, max(range.lowerBound, value))
        if usesLogarithm {
            return log(value / range.lowerBound) / log(range.upperBound / range.lowerBound)
        }
        return (value - range.lowerBound) / (range.upperBound - range.lowerBound)
    }

    private func value(at fraction: Double) -> Double {
        let fraction = min(1, max(0, fraction))
        if usesLogarithm {
            return range.lowerBound * pow(range.upperBound / range.lowerBound, fraction)
        }
        return range.lowerBound + fraction * (range.upperBound - range.lowerBound)
    }

    private func setValue(_ proposed: Double) {
        guard proposed.isFinite else { return }
        let limit = min(range.upperBound, max(range.lowerBound, proposed))
        let steps = step > 0 ? ((limit - range.lowerBound) / step).rounded() * step : limit - range.lowerBound
        let snapped = range.lowerBound + steps
        value = min(range.upperBound, max(range.lowerBound, snapped))
    }

    private func commit() {
        if draft != editBaseline,
           let parsed = try? format.parseStrategy.parse(draft.trimmingCharacters(in: .whitespacesAndNewlines)) {
            setValue(parsed)
        }
        draft = displayedValue
        editBaseline = draft
    }

    var body: some View {
        VStack(spacing: 7) {
            Text(label.uppercased())
                .font(.system(size: 9, weight: .semibold, design: .monospaced))
                .tracking(1.25)
                .foregroundStyle(Color(white: 0.78))
                .lineLimit(1)
                .accessibilityHidden(true)

            DialFace(position: dialPosition(value))
                .frame(width: 90, height: 86)
                .contentShape(.rect)
                .gesture(
                    DragGesture(minimumDistance: 1)
                        .onChanged { drag in
                            if dragStart == nil {
                                if editing {
                                    commit()
                                    editing = false
                                }
                                dragStart = dialPosition(value)
                            }
                            let travel = Double(drag.translation.width - drag.translation.height) / 160
                            setValue(self.value(at: (dragStart ?? 0) + travel))
                        }
                        .onEnded { _ in dragStart = nil }
                )
                .focusable()
                .onKeyPress(keys: [.leftArrow, .downArrow]) { _ in
                    setValue(value - step)
                    return .handled
                }
                .onKeyPress(keys: [.rightArrow, .upArrow]) { _ in
                    setValue(value + step)
                    return .handled
                }
                .accessibilityElement()
                .accessibilityLabel("\(label) dial")
                .accessibilityValue("\(displayedValue) \(unit)")
                .accessibilityAdjustableAction { direction in
                    switch direction {
                    case .increment: setValue(value + step)
                    case .decrement: setValue(value - step)
                    @unknown default: break
                    }
                }

            HStack(spacing: 4) {
                TextField(label, text: $draft)
                    .textFieldStyle(.plain)
                    .multilineTextAlignment(.trailing)
                    .font(.system(size: 13, weight: .medium, design: .monospaced))
                    .foregroundStyle(DialFace.amber)
                    .focused($editing)
                    .onSubmit(commit)
                    .accessibilityLabel("\(label) in \(unit)")
                Text(unit)
                    .font(.system(size: 9, weight: .semibold, design: .monospaced))
                    .foregroundStyle(DialFace.amber.opacity(0.76))
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 7)
            .frame(width: 92, height: 25)
            .background(Color(white: 0.075), in: .rect(cornerRadius: 4))
            .overlay {
                RoundedRectangle(cornerRadius: 4)
                    .strokeBorder(editing ? DialFace.amber : Color(white: 0.22), lineWidth: 1)
                    .allowsHitTesting(false)
            }
        }
        .frame(maxWidth: .infinity)
        .onChange(of: value, initial: true) {
            if !editing { draft = displayedValue }
        }
        .onChange(of: editing) {
            if editing {
                editBaseline = draft
            } else {
                commit()
            }
        }
    }
}

private struct DialFace: View {
    static let amber = Color(red: 1, green: 0.68, blue: 0.28)

    let position: Double
    private let start = 138.0
    private let sweep = 264.0

    var body: some View {
        Canvas { context, size in
            let center = CGPoint(x: size.width / 2, y: size.height / 2 + 0.5)
            let angle = start + sweep * position

            for index in 0...30 {
                let tick = start + sweep * Double(index) / 30
                let major = index.isMultiple(of: 5)
                let outer = point(center, radius: 43, angle: tick)
                let inner = point(center, radius: major ? 38.5 : 40.5, angle: tick)
                context.stroke(line(inner, outer), with: .color(.white.opacity(major ? 0.40 : 0.21)), lineWidth: 0.65)
            }
            context.stroke(arc(center, radius: 36, end: start + sweep), with: .color(.white.opacity(0.10)), lineWidth: 1.1)
            if position > 0 {
                context.stroke(arc(center, radius: 36, end: angle), with: .color(Self.amber),
                               style: StrokeStyle(lineWidth: 1.45, lineCap: .round))
            }

            let bezel = disc(center, radius: 32)
            context.fill(bezel, with: surface([0.66, 0.36, 0.14], center: center, radius: 32))
            context.stroke(bezel, with: .color(.black.opacity(0.85)), lineWidth: 0.9)
            for index in 0..<80 {
                let groove = angle + Double(index) * 360 / 80
                let inner = point(center, radius: 27.8, angle: groove)
                let outer = point(center, radius: 31.2, angle: groove)
                context.stroke(line(inner, outer),
                               with: .color(index.isMultiple(of: 2) ? .white.opacity(0.18) : .black.opacity(0.4)),
                               lineWidth: 0.8)
            }

            let cap = disc(center, radius: 27)
            context.fill(cap, with: surface([0.79, 0.48, 0.25], center: center, radius: 27))
            context.stroke(cap, with: .color(.white.opacity(0.25)), lineWidth: 0.65)
            for radius in stride(from: 12.0, through: 26.0, by: 1.4) {
                context.stroke(disc(center, radius: radius), with: .color(.white.opacity(0.026)), lineWidth: 0.55)
            }

            let indexStart = point(center, radius: 18, angle: angle)
            let indexTip = point(center, radius: 25.4, angle: angle)
            context.stroke(line(indexStart, indexTip), with: .color(.white.opacity(0.97)),
                           style: StrokeStyle(lineWidth: 2.4, lineCap: .round))
        }
    }

    private func point(_ center: CGPoint, radius: Double, angle: Double) -> CGPoint {
        let radians = angle * .pi / 180
        return CGPoint(x: center.x + cos(radians) * radius, y: center.y + sin(radians) * radius)
    }

    private func line(_ start: CGPoint, _ end: CGPoint) -> Path {
        Path { path in
            path.move(to: start)
            path.addLine(to: end)
        }
    }

    private func arc(_ center: CGPoint, radius: Double, end: Double) -> Path {
        Path { path in
            path.addArc(center: center, radius: radius, startAngle: .degrees(start), endAngle: .degrees(end), clockwise: false)
        }
    }

    private func disc(_ center: CGPoint, radius: Double) -> Path {
        Path(ellipseIn: CGRect(x: center.x - radius, y: center.y - radius,
                               width: 2 * radius, height: 2 * radius))
    }

    private func surface(_ grays: [Double], center: CGPoint, radius: Double) -> GraphicsContext.Shading {
        .linearGradient(Gradient(colors: grays.map { Color(white: $0) }),
                        startPoint: point(center, radius: radius, angle: 235),
                        endPoint: point(center, radius: radius, angle: 55))
    }
}
