import Foundation
import Dispatch

#if SWEEP_TOOL
@main
#endif
enum AudioSweep {
    @MainActor static func main() async {
        signal(SIGPIPE, SIG_IGN)
        let signals = [SIGINT, SIGTERM, SIGHUP]
        for sig in signals { signal(sig, SIG_IGN) }
        let job = Task { @MainActor in try await execute(Array(CommandLine.arguments.dropFirst())) }
        let listeners = signals.map { sig in
            let listener = DispatchSource.makeSignalSource(signal: sig, queue: .global())
            listener.setEventHandler { job.cancel() }
            listener.resume()
            return listener
        }
        defer { listeners.forEach { $0.cancel() } }
        do { try await job.value }
        catch { print("Stopped.", error.localizedDescription); exit(1) }
    }

    static func sine(_ hz: Double) -> ToneSettings {
        ToneSettings(wave: .sine, hz: hz, vpp: 0.2, highZ: true)
    }

    @MainActor static func execute(_ args: [String]) async throws {
        if args.count == 2, args[0] == "--summarize" { print(try SweepArchive.export(URL(fileURLWithPath: args[1])).count); return }
        if args == ["--display-on"] { try RigolDisplay.enable(); return }
        guard args.count == 2, args[0] == "--run" else { throw ScopeFailure("Use --run NEW_DIRECTORY or --display-on.") }
        let s = ScopeSession()
        let id = try await s.connect()
        guard id.hasPanel else { throw ScopeFailure("Check scope model.") }
        try await SequenceDriver.run(s, path: args[1])
        await s.disconnect()
    }
}
