import SwiftUI

/// The five LCD rows occupy lines 11 through 214 in a 320 x 234 scope capture.
/// In Fast, each label is part of its button. Screen keeps targets outside the image.
struct ScreenKeys: View {
    let feed: LiveFeed
    var strip = false
    @State private var hover: PanelKey?

    var body: some View {
        GeometryReader { area in
            let unit = area.size.height / (strip ? 215 : 234)
            let row = unit * CGFloat(ScopeMenuLayout.row)
            ForEach(Array(PanelKey.softKeys.enumerated()), id: \.element) { index, key in
                let selected = hover == key || feed.menuPreview == key
                let width = strip ? area.size.width : 46.0
                Button {
                    feed.enqueue(key)
                } label: {
                    HStack(spacing: 0) {
                        Spacer(minLength: 0)
                        Text(key.title)
                            .font(.system(size: 12, weight: .bold, design: .monospaced))
                            .foregroundStyle(selected ? Color.black : Color.white)
                            .frame(width: 35, height: min(30, row - 3))
                            .background(selected ? Color.cyan : Color(white: 0.24),
                                        in: RoundedRectangle(cornerRadius: 6))
                            .padding(.trailing, 3)
                    }
                    .frame(width: width, height: row)
                    .contentShape(Rectangle())
                    .overlay {
                        if selected && strip {
                            RoundedRectangle(cornerRadius: 5).stroke(.cyan, lineWidth: 1.5)
                        }
                    }
                }
                .buttonStyle(.plain)
                .disabled(!feed.enabled(key))
                .onHover { inside in hover = inside ? key : nil }
                .accessibilityLabel("Menu row \(key.title)")
                .help(key.hint)
                .position(x: area.size.width - width / 2,
                          y: CGFloat(ScopeMenuLayout.header) * unit + row * (CGFloat(index) + 0.5))
            }
        }
    }
}

/// Keep the menu snapshot separate from the continuously arriving trace.
/// All legends come from the instrument, including submenus and localized text.
struct FastMenu: View {
    let feed: LiveFeed
    let capture: DisplayCapture
    @State private var enlarged = false

    var body: some View {
        VStack(spacing: 5) {
            HStack {
                Button {
                    enlarged.toggle()
                } label: {
                    Label("Snapshot", systemImage: "arrow.up.left.and.arrow.down.right")
                        .font(.caption.weight(.semibold))
                }
                .help("Inspect the entire last scope menu image")
                .popover(isPresented: $enlarged) {
                    if let image = NSImage(data: capture.bytes) {
                        Image(nsImage: image).interpolation(.none).resizable()
                            .frame(width: 480, height: 351).padding(8)
                            .accessibilityLabel("Scope snapshot")
                    }
                }
                Spacer(minLength: 2)
                Button("Hide menu strip", systemImage: "xmark.circle") { feed.hideMenu() }
                    .labelStyle(.iconOnly)
                    .disabled(feed.panelBusy)
                    .help("Hide this strip without changing the scope")
            }.buttonStyle(.plain)
            if let pixels = capture.menuPixels,
               let provider = CGDataProvider(data: pixels as CFData),
               let image = CGImage(width: 60, height: 215, bitsPerComponent: 8, bitsPerPixel: 32,
                                   bytesPerRow: 240, space: CGColorSpaceCreateDeviceRGB(),
                                   bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                                   provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) {
                Image(decorative: image, scale: 1)
                    .interpolation(.none).resizable().scaledToFit()
                    .padding(.trailing, 46)
                    .overlay { ScreenKeys(feed: feed, strip: true) }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                Text("No menu image").font(.caption)
            }
            if let stamp = feed.menuDate {
                Text(stamp.formatted(date: .omitted, time: .standard))
                    .font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
            }
        }
        .padding(8)
        .frame(width: 152)
        .foregroundStyle(.white)
        .environment(\.colorScheme, .dark)
        .background(Color(red: 0.045, green: 0.08, blue: 0.11), in: RoundedRectangle(cornerRadius: 12))
    }
}
