import SwiftUI

struct TraceDisplay: View {
    let trace: WaveTrace

    var body: some View {
        let tone = trace.scale.channel == 1 ? Color(red: 1, green: 0.82, blue: 0.24) : .cyan
        VStack(spacing: 12) {
            HStack {
                Text("CH\(trace.scale.channel)").bold().foregroundStyle(tone)
                Text(trace.scale.vertical)
                Spacer()
                Text(trace.scale.horizontal)
            }
            Canvas { context, size in
                var grid = Path()
                for i in 0...12 {
                    let x = size.width * CGFloat(i) / 12
                    grid.move(to: CGPoint(x: x, y: 0))
                    grid.addLine(to: CGPoint(x: x, y: size.height))
                }
                for i in 0...10 {
                    let y = size.height * (0.5 + CGFloat(i - 5) * 25 / 260)
                    grid.move(to: CGPoint(x: 0, y: y))
                    grid.addLine(to: CGPoint(x: size.width, y: y))
                }
                context.stroke(grid, with: .color(.cyan.opacity(0.18)), lineWidth: 1)
                let values = trace.samples
                // Preserve narrow excursions. Each pixel column contains its actual
                // minimum and maximum, in time order, even on a Retina display.
                let columns = max(1, min(Int(size.width * 2), values.count))
                var path = Path()
                for x in 0..<columns {
                    let start = x * values.count / columns
                    let stop = (x + 1) * values.count / columns
                    var lo = start, hi = start
                    for i in start..<stop {
                        if values[i] < values[lo] { lo = i }
                        if values[i] > values[hi] { hi = i }
                    }
                    func point(_ i: Int) -> CGPoint {
                        CGPoint(x: size.width * CGFloat(i) / CGFloat(max(1, values.count - 1)),
                                y: size.height * (0.5 - (CGFloat(values[i]) - 128) / 260))
                    }
                    let first = point(min(lo, hi))
                    if x == 0 { path.move(to: first) } else { path.addLine(to: first) }
                    path.addLine(to: point(max(lo, hi)))
                }
                context.stroke(path, with: .color(tone), style: StrokeStyle(lineWidth: 1.45, lineJoin: .round))
            }
            .accessibilityLabel("Fast CH\(trace.scale.channel) waveform")
            HStack {
                Text("\(trace.samples.count) samples")
                Spacer()
                Text("Raw \(trace.samples.min() ?? 0)–\(trace.samples.max() ?? 0)")
            }.foregroundStyle(.secondary)
        }
        .font(.system(.callout, design: .monospaced))
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
        .padding(17)
        .background(Color(red: 0.026, green: 0.057, blue: 0.083), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct FeedBadge: View {
    let feed: LiveFeed
    var body: some View {
        TimelineView(.periodic(from: .now, by: 0.25)) { _ in
            let fresh = feed.fresh()
            let label = if !feed.live { feed.received == nil ? "STANDBY" : "PAUSED" }
                else if feed.retry > 0 { "RECONNECTING" }
                else if feed.panelBusy { "UPDATING" }
                else if fresh { "LIVE" }
                else { feed.received == nil ? "READING" : "STALE" }
            HStack(spacing: 8) {
                if fresh, let rate = feed.rate {
                    Text(String(format: "%.1f fps", rate)).foregroundStyle(.secondary)
                }
                Label(label, systemImage: fresh ? "record.circle.fill" : "circle")
                    .foregroundStyle(fresh ? Color.mint : feed.live ? .orange : .secondary)
            }.font(.system(.caption, design: .monospaced, weight: .semibold))
        }
    }
}

struct FrameWarning: View {
    let feed: LiveFeed
    var body: some View {
        TimelineView(.periodic(from: .now, by: 0.25)) { _ in
            let now = ContinuousClock.now
            if let stamp = feed.received, feed.live, !feed.fresh(at: now) || feed.sending || feed.refreshingMenu {
                Text("\(feed.refreshingMenu ? "Reading menu" : "Last frame") · \((now - stamp).components.seconds)s ago")
                    .font(.callout.bold()).foregroundStyle(.white)
                    .padding(.horizontal, 14).padding(.vertical, 8)
                    .background(.black.opacity(0.88), in: Capsule())
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(.black.opacity(0.4), in: RoundedRectangle(cornerRadius: 12))
            } else if feed.live, let change = feed.lastChange, now - change >= .seconds(6) {
                Text("Unchanged for \((now - change).components.seconds)s")
                    .font(.caption.monospacedDigit()).foregroundStyle(.orange)
                    .padding(6).background(.black.opacity(0.8), in: Capsule()).padding(8)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
            }
        }.allowsHitTesting(false)
    }
}
