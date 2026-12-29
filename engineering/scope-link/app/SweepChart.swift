import SwiftUI
import Charts

struct SweepChart: View {
    let reference: [SweepLevel]
    let current: [SweepLevel]
    private let ticks: [Double] = [20,50,100,200,500,1000,2000,5000,10000,20000]
    private var limits: ClosedRange<Double> {
        let values = (reference + current).map(\.mv)
        return min(196, floor((values.min() ?? 200) - 2))...max(208, ceil((values.max() ?? 200) + 2))
    }

    var body: some View {
        VStack(spacing: 12) {
            HStack(spacing: 18) {
                Text("mVpp").bold()
                Spacer()
                if !reference.isEmpty { Label("Reference", systemImage: "minus").foregroundStyle(.orange) }
                Label("Measured", systemImage: "circle.fill").foregroundStyle(.cyan)
                Text("200 mVpp set").foregroundStyle(.secondary)
            }.font(.callout)
            Chart {
                RuleMark(y: .value("Set", 200.0))
                    .foregroundStyle(.secondary)
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [4,4]))
                ForEach(reference) { point in
                    LineMark(x: .value("Frequency", log10(point.hz)), y: .value("mVpp", point.mv),
                             series: .value("Sweep", "Reference"))
                        .lineStyle(StrokeStyle(lineWidth: 2, dash: [6,4])).foregroundStyle(.orange)
                }
                ForEach(current) { point in
                    LineMark(x: .value("Frequency", log10(point.hz)), y: .value("mVpp", point.mv),
                             series: .value("Sweep", "Measured"))
                        .lineStyle(StrokeStyle(lineWidth: 2)).foregroundStyle(.cyan)
                    PointMark(x: .value("Frequency", log10(point.hz)), y: .value("mVpp", point.mv))
                        .foregroundStyle(.cyan).symbolSize(25)
                }
            }
            .chartYScale(domain: limits)
            .chartXScale(domain: log10(20.0)...log10(20000.0))
            .chartYAxis { AxisMarks(position: .leading) }
            .chartXAxis {
                AxisMarks(values: ticks.map { log10($0) }) { value in
                    AxisGridLine()
                    AxisValueLabel(anchor: .top) {
                        if let v = value.as(Double.self) {
                            let hz = Int(pow(10.0, v).rounded())
                            Text(hz >= 1000 ? "\(hz/1000)k" : "\(hz)")
                        }
                    }
                }
            }
            .chartXAxisLabel("Frequency (Hz)", position: .bottom, alignment: .center)
            .frame(height: 200)
        }
        .padding(16)
        .foregroundStyle(.white)
        .background(Color(red: 0.035, green: 0.09, blue: 0.14), in: RoundedRectangle(cornerRadius: 12))
        .environment(\.colorScheme, .dark)
    }
}
