import Foundation
import Dispatch

enum RunCommand {
    static func run(_ args: [String]) async -> Int32 {
        do {
            let usage = ScopeFailure("bench run PLAN.json [--execute --save NEW_DIRECTORY [--port /dev/cu.usb…]]")
            guard let file = args.first else { throw usage }
            let plan = try JSONDecoder().decode(RunPlan.self, from: Data(contentsOf: URL(fileURLWithPath: file)))
            try plan.validate()
            if args.count == 1 {
                print("Preview only. No instrument opened.\n" + plan.summary)
                return 0
            }
            guard args.count == (plan.usesInstek ? 6 : 4), args[1] == "--execute", args[2] == "--save",
                  !args[3].isEmpty, args.count == 4 || (args[4] == "--port" && InstekPort.available.contains(args[5]))
            else { throw usage }
            let port = args.count == 6 ? args[5] : ""
            let folder = URL(fileURLWithPath: args[3], isDirectory: true)
            // Let the run close outputs before handling a normal termination or a broken stdout pipe.
            signal(SIGPIPE, SIG_IGN)
            let signals = [SIGINT, SIGTERM, SIGHUP]
            for sig in signals { signal(sig, SIG_IGN) }
            let job = Task { try await AutomatedRun().execute(plan, port: port, folder: folder, echo: true) }
            let listeners = signals.map { sig in
                let listener = DispatchSource.makeSignalSource(signal: sig, queue: .global())
                listener.setEventHandler { job.cancel() }
                listener.resume()
                return listener
            }
            defer { listeners.forEach { $0.cancel() } }
            try await job.value
            return 0
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            return 1
        }
    }
}
