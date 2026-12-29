// EasyScope 3.0, two-channel SDS panel. Each code sends one action.
// Clockwise narrows the time/div and voltage/div ranges.
enum PanelKey: UInt8, CaseIterable, Sendable, Identifiable {
    case f1 = 0x26, f2 = 0x1A, f3 = 0x0D, f4 = 0x17, f5 = 0x2B
    case menu = 0x08, ch1 = 0x0E, ch2 = 0x09, math = 0x1D, ref = 0x18
    case cursor = 0x2D, measure = 0x32, acquire = 0x0A, display = 0x27
    case saveRecall = 0x19, utility = 0x24, defaultSetup = 0x1E, auto = 0x14
    case set50 = 0x2E, force = 0x0F, single = 0x23, runStop = 0x28
    case trigger = 0x1C, horizontal = 0x10
    case timePush = 0x15, ch1Push = 0x11, ch2Push = 0x1B
    case timeLeft = 0x87, timeRight = 0x90, delayLeft = 0xBA, delayRight = 0xB1
    case v1Left = 0x53, v1Right = 0x5C, pos1Left = 0x47, pos1Right = 0x3E
    case v2Left = 0x5F, v2Right = 0x68, pos2Left = 0x51, pos2Right = 0x48
    case adjustLeft = 0xE4, adjustRight = 0xDB, levelLeft = 0x66, levelRight = 0x5D

    var id: UInt8 { rawValue }
    static let softKeys: [Self] = [.f1, .f2, .f3, .f4, .f5]
    var needsMenu: Bool {
        switch self {
        case .f1, .f2, .f3, .f4, .f5, .adjustLeft, .adjustRight: true
        default: false
        }
    }
    var adjustsTrace: Bool {
        switch self {
        case .timeLeft, .timeRight, .delayLeft, .delayRight, .v1Left, .v1Right,
             .pos1Left, .pos1Right, .v2Left, .v2Right, .pos2Left, .pos2Right: true
        default: false
        }
    }
    var title: String {
        switch self {
        case .menu: "Menu"
        case .cursor: "Cursors"
        case .measure: "Measure"
        case .acquire: "Acquire"
        case .display: "Display"
        case .saveRecall: "Save/Recall"
        case .utility: "Utility"
        case .defaultSetup: "Default"
        case .auto: "Auto"
        case .set50: "Set 50%"
        case .force: "Force"
        case .single: "Single"
        case .runStop: "Run/Stop"
        case .trigger: "Trig Menu"
        case .horizontal: "Horiz Menu"
        case .timePush, .ch1Push, .ch2Push: "Push"
        case .timeLeft, .v1Left, .v2Left: "Out"
        case .timeRight, .v1Right, .v2Right: "In"
        case .pos1Left, .pos2Left: "Down"
        case .pos1Right, .pos2Right: "Up"
        case .delayLeft: "Left"
        case .delayRight: "Right"
        case .levelLeft: "Lower"
        case .levelRight: "Raise"
        case .adjustLeft: "Turn left"
        case .adjustRight: "Turn right"
        default: String(describing: self).uppercased()
        }
    }

    var name: String {
        let control: String
        switch self {
        case .v1Left, .v1Right, .ch1Push: control = "CH1 V/div"
        case .v2Left, .v2Right, .ch2Push: control = "CH2 V/div"
        case .pos1Left, .pos1Right: control = "CH1 position"
        case .pos2Left, .pos2Right: control = "CH2 position"
        case .timeLeft, .timeRight, .timePush: control = "Time/div"
        case .delayLeft, .delayRight: control = "Horizontal position"
        case .levelLeft, .levelRight: control = "Trigger level"
        case .adjustLeft, .adjustRight: control = "Universal"
        default: return title
        }
        return "\(control) · \(title)"
    }

    var hint: String {
        switch self {
        case .menu: "Show or hide the current menu on the scope"
        case .timeLeft, .v1Left, .v2Left: "\(name) · zoom out one step, more per division"
        case .timeRight, .v1Right, .v2Right: "\(name) · zoom in one step, less per division"
        case .adjustLeft, .adjustRight: "\(name) one step to adjust the selected menu item"
        case .ch1Push, .ch2Push, .timePush: "\(name) the scale knob"
        case .f1, .f2, .f3, .f4, .f5: "\(title) · select the matching row on the right edge of the scope screen"
        default: name
        }
    }
}
