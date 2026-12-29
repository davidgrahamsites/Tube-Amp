import SwiftUI

/// The right-hand bank of the two-channel EasyScope virtual panel.
struct ScopePanel: View {
    let feed: LiveFeed
    @State private var confirmation: PanelKey?
    private let aqua = Color(red: 0.27, green: 0.86, blue: 0.95)
    private let gold = Color(red: 1, green: 0.77, blue: 0.28)

    var body: some View {
        VStack(spacing: 6) {
            HStack(spacing: 6) {
                Text("SDS1062CM").font(.system(.subheadline, design: .monospaced, weight: .bold))
                Spacer()
                key(.single).frame(width: 73)
                key(.runStop, color: .mint).frame(width: 89)
            }
            if !feed.live || feed.identity?.hasPanel != true {
                Text(feed.identity == nil ? "Connect your scope and start Live." :
                        (feed.identity?.hasPanel != true ? "Panel unavailable for this firmware." : "Start Live to enable controls."))
                    .font(.callout).foregroundStyle(.secondary)
            }
            ScrollView {
                VStack(spacing: 5) {
                    row([.menu] + PanelKey.softKeys)
                    row([.measure, .acquire, .display, .cursor])
                    row([.saveRecall, .utility, .defaultSetup, .auto])
                    HStack(spacing: 6) {
                        key(.ch1, color: gold)
                        key(.ch2, color: aqua)
                        key(.math)
                        key(.ref)
                    }
                    row([.horizontal, .trigger, .set50, .force])
                    Divider()
                    HStack(spacing: 12) {
                        dial("CH1  V/div", .v1Left, .v1Right, .ch1Push, color: gold)
                        dial("CH2  V/div", .v2Left, .v2Right, .ch2Push, color: aqua)
                    }
                    HStack(spacing: 12) {
                        dial("CH1  Position", .pos1Left, .pos1Right, color: gold)
                        dial("CH2  Position", .pos2Left, .pos2Right, color: aqua)
                    }
                    Divider()
                    HStack(spacing: 12) {
                        dial("Time/div", .timeLeft, .timeRight, .timePush)
                        dial("Horizontal position", .delayLeft, .delayRight)
                    }
                    HStack(spacing: 12) {
                        dial("Trigger level", .levelLeft, .levelRight)
                        dial("Universal · menu", .adjustLeft, .adjustRight)
                    }
                }
                .padding(2)
            }
            .scrollIndicators(.visible)
        }
        .padding(10)
        .frame(width: 348)
        .background(.quaternary.opacity(0.65), in: RoundedRectangle(cornerRadius: 13))
        .overlay(RoundedRectangle(cornerRadius: 13).stroke(.primary.opacity(0.14)))
        .alert("Change scope settings?", isPresented: Binding(
            get: { confirmation != nil }, set: { if !$0 { confirmation = nil } }
        ), presenting: confirmation) { action in
            Button("Cancel", role: .cancel) {}
            Button(action.title, role: .destructive) { feed.enqueue(action) }
        } message: { action in
            Text(action == .defaultSetup ? "Default Setup replaces the current scope settings." :
                 "Auto Setup changes the scope scales and trigger. Allow several seconds.")
        }
    }

    private func row(_ keys: [PanelKey]) -> some View {
        HStack(spacing: 6) {
            ForEach(keys) { item in
                key(item, color: item == .runStop ? .mint : (item == .auto ? gold : .primary))
            }
        }
    }

    private func dial(_ label: String, _ left: PanelKey, _ right: PanelKey,
                      _ push: PanelKey? = nil, color: Color = .primary) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(label).font(.system(size: 11, weight: .semibold)).foregroundStyle(color)
            HStack(spacing: 4) {
                key(left)
                key(right)
                if let push { key(push) }
            }
        }
        .frame(maxWidth: .infinity)
    }

    private func key(_ action: PanelKey, color: Color = .primary) -> some View {
        let preview = feed.menuPreview == action
        let reveal = action.needsMenu && feed.mode != .screen && feed.capture == nil
        return Button {
            if action == .defaultSetup || action == .auto { confirmation = action }
            else { feed.enqueue(action) }
        } label: {
            Text(action.title).lineLimit(1).minimumScaleFactor(0.8)
                .font(.system(size: 12, weight: .semibold))
                .frame(maxWidth: .infinity, minHeight: 19)
                .contentShape(Rectangle())
        }
        .foregroundStyle(preview ? aqua : color)
        .buttonStyle(.bordered)
        .overlay { if preview { RoundedRectangle(cornerRadius: 6).stroke(aqua) } }
        .disabled(!feed.enabled(action))
        .controlSize(.small)
        .accessibilityLabel(action.name)
        .help(reveal ? "Preview the menu beside the trace. Press again to send \(action.name)." : action.hint)
    }
}
