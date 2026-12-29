/// Fixed, direct BNC paths for DipCheck. Unknown arguments never enable a signal.
struct DipRoute {
    let source: UInt8
    let input: UInt8
    let measure: Bool

    init?(_ option: String) {
        switch option {
        case "--check", "--measure": (source, input) = (1, 1)
        case "--check-ch2", "--measure-ch2": (source, input) = (2, 1)
        case "--check-input2", "--measure-input2": (source, input) = (1, 2)
        case "--check-both2", "--measure-both2": (source, input) = (2, 2)
        default: return nil
        }
        measure = option.hasPrefix("--measure")
    }
}
