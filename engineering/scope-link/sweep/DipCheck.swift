#if DIP_TOOL
import Foundation
import Dispatch

/// FB-361, FB-362, FB-370, FB-371 and FB-380. One direct sine connection. Build separately with -D DIP_TOOL.
@main enum DipCheck {
    struct OutputFailure: LocalizedError {
        let errorDescription: String?
    }
    static func main() async {
        let job = Task { try await run() }
        let sources = [SIGINT, SIGTERM, SIGHUP].map { sig in
            signal(sig, SIG_IGN)
            let q = DispatchSource.makeSignalSource(signal: sig, queue: .global())
            q.setEventHandler { job.cancel() }
            q.resume()
            return q
        }
        defer { sources.forEach { $0.cancel() } }
        do { try await job.value }
        catch { print("Stopped.", error.localizedDescription); exit(1) }
    }

    static func run() async throws {
        let path = CommandLine.arguments
        guard path.count == 3, let route = DipRoute(path[1]) else {
            throw ScopeFailure("Choose a supported check or measurement and a new folder.")
        }
        let input = route.input
        let source: BenchChannel = route.source == 2 ? .two : .one
        let log = try Record(path[2])
        log.note("Rigol \(source.label) to Siglent CH\(input)")
        log.note("Period check: moving mean over 1/10 cycle, unfiltered amplitudes.")
        let scope = ScopeSession()
        guard try await scope.connect().hasPanel else { throw ScopeFailure("Check the scope.") }
        let before = try await scope.trace(channel: input)
        let initial = try RangeControl.timebase(before, channel: input)
        log.note("Initial \(initial) us/div, \(before.scale.vertical)")
        let image = try await log.screen("before", scope: scope)
        if input == 2 {
            guard initial == 25000 else { throw ScopeFailure("Set 25 ms/div before starting.") }
            try ScreenMeter.checkInput2(image)
        } else {
            try ScreenMeter.checkSetup(image)
        }
        do {
            let port = try RigolPort()
            let g = try Rigol(port)
            defer { try? RigolDisplay.release(port) }
            let settings = try g.read()
            try log.generator("before", settings)
            guard settings.map(\.outputOn) == [false,false] else { throw ScopeFailure("Already on.") }
            try g.checkContinuous(source)
            log.note("Both outputs OFF on entry.")
            if !route.measure { return }
            try await RangeControl.set(scope, us: 5000, log: log, channel: input)
            try await measure(scope, port, g, log, source, input)
        } catch let e as OutputFailure {
            throw e
        } catch {
            log.note(error.localizedDescription)
            try? await reset(scope, initial, log, input)
            throw error
        }
        try await reset(scope, initial, log, input)
        await scope.disconnect()
    }

    static func reset(_ s: ScopeSession, _ us: Int, _ log: Record, _ input: UInt8) async throws {
        let v = try await s.trace(channel: input).scale.vertical
        if v == "100 mV/div" { try await s.press(input == 2 ? .v2Right : .v1Right); try await Task.sleep(for: .milliseconds(750)) }
        try await RangeControl.set(s, us: us, log: log, channel: input)
        try await Task.sleep(for: .milliseconds(1400))
        let finalScreen = try await log.screen("off", scope: s)
        if input == 2 {
            try ScreenMeter.checkInput2(finalScreen)
            let actual = try RangeControl.timebase(await s.trace(channel: input), channel: input)
            guard actual == us else { throw ScopeFailure("Check the restored CH2 timebase.") }
        }
        log.note("Restored \(us) us/div, 50 mV/div")
    }

    static func measure(_ s: ScopeSession, _ port: RigolPort, _ g: Rigol, _ log: Record, _ source: BenchChannel, _ input: UInt8) async throws {
        let idle: BenchChannel = source == .one ? .two : .one
        let initial = AudioSweep.sine(1000)
        try port.send("DISPLAY ON")
        try g.apply(initial, to: source)
        try g.confirmOff(idle)
        try Task.checkCancellation()
        var problem: Error?
        do {
            try g.start(initial, on: source)
            try await Task.sleep(for: .milliseconds(1200))
            let blocks = [(50,5,[1000,80,90,100,110,125,160,1000,100]),
                          (100,5,[100,1000,125,80,100,1000]),
                          (50,5,[1000,100]), (50,10,[100,1000,125,80,1000,100])]
            for (i, block) in blocks.enumerated() {
                let (mv,ms,list) = block
                if i == 1 || i == 2 {
                    let coarser: PanelKey = input == 2 ? .v2Left : .v1Left
                    let finer: PanelKey = input == 2 ? .v2Right : .v1Right
                    try await s.press(i == 1 ? coarser : finer)
                    try await Task.sleep(for: .milliseconds(950))
                }
                if i == 3 { try await RangeControl.set(s, us: 10000, log: log, channel: input) }
                for (j,hz) in list.enumerated() {
                    try Task.checkCancellation()
                    let name = "\(i+1)-\(j+1)-\(mv)mV-\(ms)ms-\(hz)Hz"
                    try port.send("DISPLAY ON")
                    try port.send("FREQ\(source.suffix) \(hz)")
                    try await Task.sleep(for: .milliseconds(1080))
                    var actual = try g.read(source)
                    if actual.frequencyHz != Double(hz) {
                        try g.verify(actual, AudioSweep.sine(actual.frequencyHz), enabled: true)
                        try g.confirmOff(idle)
                        try log.generator(name + "-rejected", [actual])
                        try Task.checkCancellation()
                        try port.send("FREQ\(source.suffix) \(hz)")
                        try await Task.sleep(for: .milliseconds(950))
                        actual = try g.read(source)
                    }
                    try log.generator(name, [actual])
                    try g.verify(actual, AudioSweep.sine(Double(hz)), enabled: true)
                    try g.confirmOff(idle)
                    do {
                        try await acquire(s, log, name, mv, ms, hz, input)
                    } catch {
                        if !Task.isCancelled {
                            _ = try? await log.screen(name + "-unsettled", scope: s)
                            if let t = try? await s.trace(channel: input) {
                                try? log.save(name + "-unsettled.bin",Data(t.samples))
                                log.note("Unsettled Siglent CH\(input) span \(t.samples.min() ?? 0) ... \(t.samples.max() ?? 0)")
                            }
                        }
                        throw error
                    }
                    try g.verify(g.read(source), AudioSweep.sine(Double(hz)), enabled: true)
                    log.note("Checked \(name)")
                }
            }
        } catch { problem = error }
        do {
            try g.off(source) { log.note("\(source.label) OFF attempt \($0)") }
            try g.confirmOff(idle)
            log.note("Verified both outputs OFF.")
        } catch { throw OutputFailure(errorDescription: "OFF unconfirmed. Check the Rigol. " + error.localizedDescription) }
        try g.apply(initial, to: source)
        let out = try g.read()
        try log.generator("after", out)
        guard out.map(\.outputOn) == [false,false] else { throw OutputFailure(errorDescription:"Check the Rigol outputs.") }
        if let error = problem { throw error }
    }

    static func acquire(_ s: ScopeSession, _ log: Record, _ name: String,
                        _ mv: Int, _ ms: Int, _ hz: Int, _ input: UInt8) async throws {
        let expected = 15000.0 / (Double(hz * ms * 12) / 1000)
        for n in 1...3 {
            for attempt in 1...3 {
                try await Task.sleep(for: .milliseconds(attempt == 1 ? 200 : 620))
                let t = try await SequenceDriver.freshTrace(s, channel: input)
                guard t.scale.channel == input, t.scale.vertical == "\(mv) mV/div", t.scale.horizontal == "\(ms) ms/div" else {
                    throw ScopeFailure("Scale changed. \(t.scale.vertical), \(t.scale.horizontal)")
                }
                var ready = false
                var edges = [Int]()
                // Reject isolated spikes in the timing detector only. Save the original trace.
                let width = max(1, Int(expected / 10))
                let raw = Array(t.samples)
                var total = 0
                for (i, x) in raw.enumerated() {
                    total += Int(x)
                    if i >= width { total -= Int(raw[i - width]) }
                    if i + 1 < width { continue }
                    if total < 119 * width { ready = true }
                    if total >= 132 * width && ready {
                        ready = false
                        edges.append(i)
                    }
                }
                let period = edges.count < 2 ? 0 : Double(edges.last! - edges.first!) / Double(edges.count - 1)
                let tolerable = max(0.025 * expected, 6.0)
                let uniform = zip(edges, edges.dropFirst()).allSatisfy { abs(Double($1-$0)-expected) < tolerable }
                let ok = uniform && abs(period/expected - 1) < 0.015
                let stem = name + "-\(n)" + (ok ? "" : "-rejected-\(attempt)")
                try log.save(stem+".bin", Data(t.samples))
                log.note("\(stem) period \(period) samples, \(t.scale.vertical), \(t.scale.horizontal)")
                if ok { break }
                if attempt == 3 { throw ScopeFailure("Wrong trace period.") }
            }
        }
        let screen = try await log.screen(name, scope: s)
        if input == 2 { try ScreenMeter.checkInput2(screen, millivolts: mv) }
    }
}
#endif

