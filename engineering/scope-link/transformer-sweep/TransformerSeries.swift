import Foundation
import Dispatch

@main enum TransformerSeries {
    static let frequencies = [1000.0] + SequenceDriver.frequencies + [1000.0]
    static func timebase(_ hz: Double) -> Int { hz == 1000 ? 250 : RangeControl.target(hz) }
    static var plan: String {
        "step,hz,us_per_div\n" + frequencies.enumerated().map {
            String(format:"%02d,%@,%d\n", $0.offset+1,SequenceDriver.frequencyField($0.element),timebase($0.element))
        }.joined()
    }
    @MainActor static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        guard args.count == 2, ["--output","--input"].contains(args[0]) else { print(plan); return }
        signal(SIGPIPE,SIG_IGN)
        let signals = [SIGINT, SIGTERM, SIGHUP]
        for sig in signals { signal(sig,SIG_IGN) }
        let job = Task { @MainActor in try await collect(args[1], output: args[0]=="--output") }
        let listeners = signals.map { sig in
            let l = DispatchSource.makeSignalSource(signal:sig,queue:.global())
            l.setEventHandler { @Sendable in job.cancel() }
            l.resume()
            return l
        }
        defer { listeners.forEach { $0.cancel() } }
        do { try await job.value }
        catch { print("Stopped.",error.localizedDescription); exit(1) }
    }
    @MainActor static func collect(_ path:String, output:Bool) async throws {
        let log = try Record(path)
        try log.save("schedule.csv",Data(plan.utf8))
        let s = ScopeSession()
        let id = try await s.connect()
        guard id.hasPanel else {throw ScopeFailure("Unexpected scope")}
        let mv = output ? 500 : 100
        try await RangeControl.set(s,us:250,log:log,millivolts:mv)
        try await check(s,output:output,us:250)
        try await log.screen("idle",scope:s)
        let port = try RigolPort()
        let rigol = try Rigol(port)
        defer { do { try RigolDisplay.release(port) } catch { log.note("Check LOCAL.") } }
        let initial = try rigol.read()
        try log.generator("before",initial)
        guard initial.allSatisfy({!$0.outputOn}) else { throw ScopeFailure("Unexpected live output.") }
        try rigol.checkContinuous(.one)
        let ref=AudioSweep.sine(1000)
        try rigol.apply(ref,to:.one)
        try rigol.confirmOff(.two)
        let deadline = ContinuousClock.now.advanced(by:.seconds(540))
        do {
            try rigol.start(ref,on:.one)
            for (i,hz) in frequencies.enumerated() {
                try Task.checkCancellation()
                guard ContinuousClock.now < deadline, (20...20000).contains(hz) else { throw ScopeFailure("Stopped at test limit.") }
                let code=String(format:"%02d",i+1), us=timebase(hz)
                let setting=AudioSweep.sine(hz)
                if i>0 { try port.send("FREQ "+SequenceDriver.frequencyField(hz)) }
                try port.send("DISPLAY ON")
                try await RangeControl.set(s,us:us,log:log,millivolts:mv)
                try await Task.sleep(for:.milliseconds(810))
                var state=try rigol.read(.one)
                if abs(state.frequencyHz-hz) > hz*1e-6 {
                    try rigol.verify(state,AudioSweep.sine(state.frequencyHz),enabled:true)
                    try rigol.confirmOff(.two)
                    try log.generator(code+"-rejected",[state])
                    try Task.checkCancellation()
                    try port.send("FREQ "+SequenceDriver.frequencyField(hz))
                    try await Task.sleep(for:.milliseconds(1000))
                    state=try rigol.read(.one)
                }
                try rigol.verify(state,setting,enabled:true)
                try rigol.confirmOff(.two)
                try log.generator(code,[state])
                try await check(s,output:output,us:us)
                for sample in 1...3 {
                    try Task.checkCancellation()
                    try await Task.sleep(for:.milliseconds(300))
                    try await log.screen("\(code)-\(sample)",scope:s)
                }
                try rigol.verify(rigol.read(.one),setting,enabled:true)
                try rigol.confirmOff(.two)
                log.note("Complete \(code) at \(hz) Hz, \(us) us/div")
            }
        } catch {
            log.note("Stopping. "+error.localizedDescription)
            try rigol.off(.one)
            try rigol.confirmOff(.two)
            log.note("Both outputs OFF on stop.")
            throw error
        }
        try rigol.off(.one)
        try rigol.confirmOff(.two)
        log.note("Both outputs OFF.")
        let final=try rigol.read()
        try log.generator("after",final)
        guard final.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Check outputs.")}
        try await Task.sleep(for:.milliseconds(650))
        try await log.screen("off",scope:s)
        await s.disconnect()
    }
    static func check(_ s:ScopeSession,output:Bool,us:Int) async throws {
        for ch in (output ? [UInt8(1),2] : [UInt8(1)]) {
            let t=try await s.trace(channel:ch)
            let now=try RangeControl.timebase(t,channel:ch,millivolts:output ? 500 : 100)
            guard now==us, t.scale.running,t.scale.enabled,t.samples.count==15000 else { throw ScopeFailure("Scope settings changed.") }
            guard !t.samples.contains(0),!t.samples.contains(255) else { throw ScopeFailure("CH\(ch) at a raw limit.") }
        }
    }
}

