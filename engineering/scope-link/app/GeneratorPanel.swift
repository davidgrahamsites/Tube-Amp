import SwiftUI

struct GeneratorPanel: View {
    @Bindable var generator: GeneratorState

    private static let amber = Color(red: 1, green: 0.71, blue: 0.30)
    private static let ink = Color(red: 0.89, green: 0.87, blue: 0.81)

    var body: some View {
        ScrollView {
            VStack(spacing: 12) {
                Text("FUNCTION GENERATOR")
                    .font(.system(size: 12, weight: .semibold, design: .monospaced))
                    .tracking(2)
                    .foregroundStyle(Self.ink)
                    .accessibilityAddTraits(.isHeader)

                display
                waveformKeys
                dials
                secondarySettings
                outputKey

                Text(generator.note)
                    .font(.caption)
                    .foregroundStyle(Self.ink.opacity(0.80))
                    .multilineTextAlignment(.center)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, minHeight: 24)
            }
            .padding(17)
        }
        .scrollIndicators(.hidden)
        .padding(5)
        .frame(width: 334)
        .background { faceplate }
        .environment(\.colorScheme, .dark)
    }

    private var display: some View {
        HStack(spacing: 11) {
            WaveMark(wave: generator.waveform)
                .stroke(Self.amber, style: StrokeStyle(lineWidth: 1.65, lineCap: .round, lineJoin: .round))
                .frame(width: 80, height: 24)
                .shadow(color: Self.amber.opacity(0.42), radius: 4)
                .accessibilityHidden(true)
            Rectangle()
                .fill(Self.amber.opacity(0.21))
                .frame(width: 1, height: 39)
                .accessibilityHidden(true)
            VStack(alignment: .trailing, spacing: 3) {
                Text(displayHeadline)
                    .font(.system(size: 21, weight: .semibold, design: .monospaced))
                    .lineLimit(1)
                    .minimumScaleFactor(0.65)
                Text("\(generator.level.formatted(.number.precision(.fractionLength(0)))) dBFS")
                    .font(.system(size: 13, weight: .medium, design: .monospaced))
                    .lineLimit(1)
                    .foregroundStyle(Self.amber.opacity(0.82))
            }
            .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .foregroundStyle(Self.amber)
        .padding(.horizontal, 13)
        .frame(height: 65)
        .background {
            RoundedRectangle(cornerRadius: 8)
                .fill(LinearGradient(colors: [Color(red: 0.12, green: 0.065, blue: 0.02), .black],
                                     startPoint: .bottom, endPoint: .top))
        }
        .overlay {
            RoundedRectangle(cornerRadius: 8)
                .strokeBorder(.black, lineWidth: 3)
                .padding(1)
        }
        .overlay {
            RoundedRectangle(cornerRadius: 8)
                .strokeBorder(.white.opacity(0.28), lineWidth: 1)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Generator settings")
    }

    private var displayHeadline: String {
        if generator.waveform == .noise { return "WHITE NOISE" }
        if generator.waveform == .sweep { return "LOG SWEEP" }
        return "\(generator.frequency.formatted(.number.grouping(.never).precision(.fractionLength(2)))) Hz"
    }

    private var waveformKeys: some View {
        HStack(spacing: 4) {
            ForEach(GeneratorWave.allCases) { wave in
                let selected = generator.waveform == wave
                VStack(spacing: 4) {
                    statusLED(selected).accessibilityHidden(true)
                    Button {
                        generator.waveform = wave
                    } label: {
                        WaveMark(wave: wave)
                            .stroke(Self.ink, style: StrokeStyle(lineWidth: 1.5, lineCap: .round, lineJoin: .round))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 7)
                            .frame(maxWidth: .infinity)
                            .frame(height: 31)
                    }
                    .buttonStyle(InstrumentKey())
                    .accessibilityLabel(wave.rawValue)
                    .accessibilityAddTraits(selected ? .isSelected : [])
                    .help(wave.rawValue)

                    Text(wave.keyLegend)
                        .font(.system(size: 8, weight: .medium, design: .monospaced))
                        .foregroundStyle(Self.ink.opacity(0.87))
                        .lineLimit(1)
                        .accessibilityHidden(true)
                }
            }
        }
        .disabled(generator.running)
    }

    private var dials: some View {
        HStack(spacing: 18) {
            if generator.waveform != .noise {
                GeneratorDial(label: generator.waveform == .sweep ? "Start frequency" : "Frequency",
                              unit: "Hz", value: $generator.frequency,
                              range: 20...20_000, step: 0.1, scale: .logarithmic)
                    .disabled(generator.running)
            }
            GeneratorDial(label: "Level", unit: "dBFS", value: $generator.level, range: -80...0, step: 1)
                .disabled(generator.stopping)
                .onChange(of: generator.level) { generator.updateLevel() }
        }
    }

    @ViewBuilder
    private var secondarySettings: some View {
        if generator.waveform == .pulse {
            parameter("Duty cycle", value: $generator.duty, unit: "%")
                .disabled(generator.running)
        }
        if generator.waveform == .sweep {
            HStack(spacing: 14) {
                parameter("End", value: $generator.endFrequency, unit: "Hz")
                parameter("Repeat", value: $generator.sweepSeconds, unit: "s")
            }
            .disabled(generator.running)
        }
    }

    private var outputKey: some View {
        Button {
            if generator.running {
                Task { await generator.stop() }
            } else {
                generator.start()
            }
        } label: {
            HStack(spacing: 10) {
                statusLED(generator.running, diameter: 8)
                Text(generator.running ? "OUTPUT ON" : "OUTPUT OFF")
                    .font(.system(size: 12, weight: .semibold, design: .monospaced))
                    .tracking(1.7)
                    .foregroundStyle(Self.ink)
            }
            .frame(width: 157, height: 35)
        }
        .buttonStyle(InstrumentKey())
        .disabled(generator.stopping)
        .accessibilityLabel(generator.running ? "Stop signal output" : "Start signal output")
    }

    private func statusLED(_ active: Bool, diameter: CGFloat = 5) -> some View {
        Circle()
            .fill(active ? Self.amber : Color(white: 0.14))
            .overlay { Circle().strokeBorder(.black.opacity(0.65), lineWidth: 0.7) }
            .frame(width: diameter, height: diameter)
            .shadow(color: active ? Self.amber.opacity(0.9) : .clear, radius: 5)
    }

    private var faceplate: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 15)
                .fill(LinearGradient(colors: [Color(white: 0.67), Color(white: 0.34), Color(white: 0.59)],
                                     startPoint: .topLeading, endPoint: .bottomTrailing))
            RoundedRectangle(cornerRadius: 12)
                .fill(LinearGradient(colors: [Color(white: 0.24), Color(white: 0.13), Color(white: 0.18)],
                                     startPoint: .topLeading, endPoint: .bottomTrailing))
                .strokeBorder(.black.opacity(0.85), lineWidth: 1)
                .padding(4)
            Canvas { context, size in
                var light = Path()
                var dark = Path()
                for index in 0..<Int(size.height) {
                    let y = CGFloat(index) + 0.5
                    if index % 3 == 0 {
                        light.move(to: CGPoint(x: 0, y: y))
                        light.addLine(to: CGPoint(x: size.width, y: y))
                    } else if index % 7 == 0 {
                        dark.move(to: CGPoint(x: 0, y: y))
                        dark.addLine(to: CGPoint(x: size.width, y: y))
                    }
                }
                context.stroke(light, with: .color(.white.opacity(0.034)), lineWidth: 0.55)
                context.stroke(dark, with: .color(.black.opacity(0.14)), lineWidth: 0.7)
            }
            .clipShape(.rect(cornerRadius: 12))
            .padding(5)

            VStack {
                HStack { screw; Spacer(); screw }
                Spacer()
                HStack { screw; Spacer(); screw }
            }
            .padding(11)
        }
        .overlay {
            RoundedRectangle(cornerRadius: 15)
                .strokeBorder(.white.opacity(0.25), lineWidth: 1)
        }
        .accessibilityHidden(true)
    }

    private var screw: some View {
        Circle().fill(Color(white: 0.105))
            .overlay { Circle().strokeBorder(.white.opacity(0.34), lineWidth: 0.65) }
            .overlay {
                Image(systemName: "plus")
                    .font(.system(size: 5, weight: .semibold))
                    .foregroundStyle(.black)
                    .rotationEffect(.degrees(28))
            }
            .frame(width: 9, height: 9)
    }

    private func parameter(_ title: String, value: Binding<Double>, unit: String) -> some View {
        HStack(spacing: 5) {
            Text(title).font(.caption).foregroundStyle(Self.ink)
            TextField(title, value: value, format: .number.grouping(.never))
                .multilineTextAlignment(.trailing)
                .font(.system(.callout, design: .monospaced))
                .frame(width: 49)
                .labelsHidden()
            Text(unit).font(.caption).foregroundStyle(Self.ink)
        }
    }
}

private struct InstrumentKey: ButtonStyle {
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background {
                RoundedRectangle(cornerRadius: 6)
                    .fill(LinearGradient(colors: [Color(white: configuration.isPressed ? 0.10 : 0.24),
                                                  Color(white: 0.065)],
                                         startPoint: .top, endPoint: .bottom))
            }
            .overlay {
                RoundedRectangle(cornerRadius: 6).strokeBorder(.black, lineWidth: 1.3)
            }
            .overlay {
                RoundedRectangle(cornerRadius: 5)
                    .strokeBorder(.white.opacity(0.17), lineWidth: 0.8)
                    .padding(2)
            }
            .contentShape(.rect)
            .shadow(color: .black.opacity(0.5), radius: configuration.isPressed ? 0 : 1.2, y: 1.3)
            .opacity(enabled ? 1 : 0.66)
    }
}

private struct WaveMark: Shape {
    let wave: GeneratorWave

    func path(in rect: CGRect) -> Path {
        let samples: [(Double, Double)]
        switch wave {
        case .square:
            samples = [(0, 0.75), (0.24, 0.75), (0.24, 0.22), (0.72, 0.22), (0.72, 0.75), (1, 0.75)]
        case .triangle:
            samples = [(0, 0.80), (0.5, 0.18), (1, 0.80)]
        case .sawtooth:
            samples = [(0, 0.77), (0.72, 0.22), (0.72, 0.77), (1, 0.77)]
        case .pulse:
            samples = [(0, 0.75), (0.38, 0.75), (0.38, 0.18), (0.61, 0.18), (0.61, 0.75), (1, 0.75)]
        case .noise:
            samples = [0.53, 0.81, 0.23, 0.61, 0.30, 0.72, 0.35, 0.65, 0.17, 0.50]
                .enumerated().map { (Double($0.offset) / 9, $0.element) }
        case .sine, .sweep:
            samples = (0...72).map { index in
                let x = Double(index) / 72
                let cycles = wave == .sweep ? x + 2 * x * x : x
                return (x, 0.5 - 0.34 * sin(2 * .pi * cycles))
            }
        }
        return Path { path in
            for (index, point) in samples.enumerated() {
                let coordinate = CGPoint(x: rect.minX + rect.width * point.0,
                                         y: rect.minY + rect.height * point.1)
                if index == 0 { path.move(to: coordinate) } else { path.addLine(to: coordinate) }
            }
        }
    }
}
