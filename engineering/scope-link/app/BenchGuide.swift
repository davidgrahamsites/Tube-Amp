import SwiftUI

/// Reference only. The illustration and manually entered values never appear as live data.
struct BenchGuide: View {
    let book: BenchNotebook
    @State private var enlarged = false
    private static let drawing: NSImage? = {
        guard let url = Bundle.main.url(forResource: "MableWiring", withExtension: "png"),
              let data = try? Data(contentsOf: url), let image = NSImage(data: data), image.isValid else { return nil }
        return image
    }()
    private var run: BenchRun { book.run }
    private var transformer: Bool { book.step.rawValue <= BenchStep.review.rawValue }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("BENCH GUIDE", systemImage: "list.clipboard")
                Spacer()
                Text(transformer ? "MATR0206   /   1 kHz" : "SEPARATE FIXTURE")
            }
            .foregroundStyle(.mint)
            .font(.system(.caption, design: .monospaced, weight: .bold))
            if transformer {
                Button { enlarged = true } label: {
                    if let image = Self.drawing {
                        Image(nsImage: image).resizable().interpolation(.high).scaledToFit()
                            .accessibilityLabel("Enlarge the one-probe wiring drawing")
                    } else {
                        Label("Missing wiring drawing. Check the installation.", systemImage: "exclamationmark.triangle")
                    }
                }
                .buttonStyle(.plain)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .help("Enlarge the wiring drawing")
                .sheet(isPresented: $enlarged) {
                    if let image = Self.drawing {
                        VStack {
                            ScrollView([.horizontal, .vertical]) {
                                Image(nsImage: image).resizable().interpolation(.high).frame(width: 1100, height: 852.5)
                            }
                            Button("Done") { enlarged = false }.keyboardShortcut(.cancelAction)
                        }.frame(minWidth: 650, idealWidth: 990, minHeight: 450, idealHeight: 690).padding()
                    }
                }
                HStack(spacing: 6) {
                    tile("B–P1", run.p1, "Ω", .windings)
                    tile("B–P2", run.p2, "Ω", .windings)
                    tile("LOAD", run.pair, "kΩ", .load)
                }
                HStack(spacing: 6) {
                    ForEach(BenchRun.levels) { point in
                        tile(point == .before ? "INPUT" : point == .output ? "OUTPUT" : "REPEAT",
                             run.values[point.key] ?? "", run.method.unit(for: point), point)
                    }
                }
                Text("Manual readings  ·  Select a field to open its step")
                    .font(.caption).foregroundStyle(.secondary)
            } else {
                Spacer()
                Image(systemName: book.step == .powered ? "lock.shield" : "waveform.path.ecg")
                    .font(.system(size: 36)).foregroundStyle(.orange)
                Text(book.step.name).font(.title2.bold())
                Text(book.step == .mute ? "Use the clock fixture alone. Record both timing intervals."
                     : book.step == .powered ? "No drive. Check the load, isolation, instruments and covers first."
                     : "Record independently measured pairs. Keep the two windings isolated.")
                    .foregroundStyle(.secondary)
                Spacer()
                Text("The 1 kHz hookup applies only to steps 1–6.").font(.callout)
            }
        }
        .padding(15).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
        .environment(\.colorScheme, .dark)
        .background(Color(red: 0.026, green: 0.057, blue: 0.083), in: RoundedRectangle(cornerRadius: 12))
    }

    private func tile(_ title: String, _ value: String, _ unit: String, _ step: BenchStep) -> some View {
        Button { book.step = step } label: {
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.system(.caption2, design: .monospaced, weight: .medium)).foregroundStyle(.secondary)
                Text("\(value.isEmpty ? "—" : value) \(unit)")
                    .font(.system(.callout, design: .monospaced, weight: .semibold))
                    .foregroundStyle(book.step == step ? .yellow : .white)
            }
            .lineLimit(1).minimumScaleFactor(0.65).padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(.white.opacity(0.075), in: RoundedRectangle(cornerRadius: 7))
        }.buttonStyle(.plain)
    }
}
