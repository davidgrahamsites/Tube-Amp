#if DIP_SCREEN_CHECK
import Foundation

/// Read only the saved display frames. No USB or session code is linked.
@main enum DipScreens {
    struct CheckFailure: Error { let file: String }
    static func main() throws {
        guard (2...3).contains(CommandLine.arguments.count) else { throw CheckFailure(file: "Supply the comparison folder.") }
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let entry = try Data(contentsOf: root.appendingPathComponent("entry.png"))
        let negative = CommandLine.arguments.count == 3
            ? URL(fileURLWithPath: CommandLine.arguments[2])
            : root.appendingPathComponent("initial.png")
        let old = try Data(contentsOf: negative)
        try ScreenMeter.checkInput2(entry)
        guard (try? ScreenMeter.checkInput2(old)) == nil,
              (try? ScreenMeter.checkInput2(entry, millivolts: 100)) == nil,
              (try? ScreenMeter.checkInput2(entry, millivolts: 20)) == nil,
              (try? ScreenMeter.checkInput2(Data())) == nil else { throw CheckFailure(file: "Entry checks") }
        print("PASS CH2 DC and 50 mV/div. Rejected CH1, two wrong scales and an empty screen.")
        let contents = try String(contentsOf: root.appendingPathComponent("complete.txt"), encoding: .utf8)
        let runs = contents.split(separator: "\n")
        guard Set(runs).count == runs.count, !runs.isEmpty else { throw CheckFailure(file: "complete.txt") }
        for run in runs {
            let parent = URL(fileURLWithPath: String(run), isDirectory: true)
            let dir = parent.appendingPathComponent("readings", isDirectory: true)
            let frames = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)
                .filter { $0.lastPathComponent.hasSuffix("Hz.png") }
            guard frames.count == 23 else { throw CheckFailure(file: dir.path) }
            for file in frames + ["before.png", "off.png"].map({ dir.appendingPathComponent($0) }) {
                let mv = file.lastPathComponent.hasPrefix("2-") ? 100 : 50
                let data = try Data(contentsOf: file)
                try ScreenMeter.checkInput2(data, millivolts: mv)
                guard (try? ScreenMeter.checkInput2(data, millivolts: 150-mv)) == nil else {
                    throw CheckFailure(file: file.path)
                }
            }
            print("PASS CH2 DC symbol and range. 23 measurements plus entry and shutdown.", parent.lastPathComponent)
        }
        print("PASS", runs.count * 23, "measurement screens and", runs.count * 2, "entry and shutdown screens.")
    }
}
#endif
