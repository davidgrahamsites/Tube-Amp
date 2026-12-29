import Foundation
import Dispatch

// Loose Mable only. Confirm the hookup for the selected run before enabling output.
// Loaded side uses the paired 2 V/div traces. The driven winding uses CH1 at 200 mV/div.
@main enum FiveTones {
    static let input = CommandLine.arguments.dropFirst().first == "--five-input"
    static let scopeScale = input ? 200 : 2000
    static let bass = ["--bass","--preview-bass"].contains(CommandLine.arguments.dropFirst().first ?? "")
    static let bands = bass ? [(40,5000),(20,10000)] : [(1000,250),(200,1000),(82,2500),(40,5000),(20,10000)]
    static let levels = [200,358,500,710,850,1000,200]
    static var plan:String {
        var p="step,hz,us,mv\n"
        for (hz,us) in bands {
            for (i,mv) in levels.enumerated() {
                p+="\(hz)-\(i+1),\(hz),\(us),\(mv)\n"
            }
        }
        return p
    }
    @MainActor static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        guard args.count == 2, ["--five","--bass","--five-input"].contains(args[0]) else { print(plan); return }
        signal(SIGPIPE,SIG_IGN)
        let signals = [SIGINT, SIGTERM, SIGHUP]
        for sig in signals { signal(sig,SIG_IGN) }
        let job = Task { @MainActor in try await collect(args[1]) }
        let listeners = signals.map { sig in
            let l = DispatchSource.makeSignalSource(signal:sig,queue:.global())
            l.setEventHandler { @Sendable in job.cancel() }
            l.resume()
            return l
        }
        defer { listeners.forEach { $0.cancel() } }
        do { try await job.value }
        catch { print("Stopped.",error); exit(1) }
    }
    static func verifyScope(_ s:ScopeSession,us:Int) async throws {
        for ch in (input ? [UInt8(1)] : [UInt8(1),2]) {
            let t=try await s.trace(channel:ch)
            guard try RangeControl.timebase(t,channel:ch,millivolts:scopeScale)==us,
                t.scale.enabled,t.scale.running,t.samples.count==15000,
                !t.samples.contains(0),!t.samples.contains(255) else {throw ScopeFailure("Check ranges or sample limits.")}
        }
    }

    // Run only with source OFF. The fit process has no instrument access.
    static func assess(_ log:Record,code:String) throws -> Bool {
        let p=Process()
        p.executableURL=URL(fileURLWithPath:"/usr/local/bin/python3")
        let check=input ? "five_input.py" : "five_fit.py"
        p.arguments=["-B","transformer-sweep/"+check,log.folder.path,code] + (bass ? ["--bass"] : [])
        try p.run()
        p.waitUntilExit()
        guard p.terminationReason == .exit, [0,10].contains(p.terminationStatus) else {
            throw ScopeFailure("Check paired fit at "+code)
        }
        return p.terminationStatus==0
    }

    @MainActor static func collect(_ path:String) async throws {
        let log=try Record(path)
        try log.save("schedule.csv",Data(plan.utf8))
        if input {try log.save("input.flag",Data("CH1 at 8 ohms, ground at 0. CH2 unplugged.\n".utf8))}
        if bass {try log.save("bass.flag",Data("Check 500 mVpp reference too.\n".utf8))}
        let s=ScopeSession()
        let id=try await s.connect()
        guard id.hasPanel else {throw ScopeFailure("Unexpected scope.")}
        let port=try RigolPort()
        let rigol=try Rigol(port)
        defer {do {try RigolDisplay.release(port)} catch {log.note("Check LOCAL.")}}
        let before=try rigol.read()
        try log.generator("before",before)
        guard before.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Unexpected live output.")}
        try rigol.checkContinuous(.one)
        let deadline=ContinuousClock.now.advanced(by:.seconds(780))
        do {
            for (hz,us) in bands {
                try rigol.confirmOff(.one)
                try rigol.confirmOff(.two)
                try await RangeControl.set(s,us:us,log:log,millivolts:scopeScale)
                try await verifyScope(s,us:us)
                try await log.screen("\(hz)-idle",scope:s)
                var climbing=true
                for (i,mv) in levels.enumerated() {
                    if !climbing && i<levels.count-1 {continue}
                    try Task.checkCancellation()
                    guard ContinuousClock.now<deadline, (200...1000).contains(mv) else {throw ScopeFailure("Drive limit.")}
                    let code="\(hz)-\(i+1)"
                    let set=ToneSettings(wave:.sine,hz:Double(hz),vpp:Double(mv)/1000,highZ:true)
                    try rigol.confirmOff(.two)
                    try rigol.apply(set,to:.one)
                    try rigol.start(set,on:.one)
                    try await Task.sleep(for:.milliseconds(hz<=40 ? 1250 : 780))
                    let state=try rigol.read()
                    try rigol.verify(state[0],set,enabled:true)
                    guard !state[1].outputOn else {throw ScopeFailure("Check channel 2.")}
                    try log.generator(code,state)
                    try await verifyScope(s,us:us)
                    for n in 1...2 {
                        try Task.checkCancellation()
                        try await log.screen("\(code)-\(n)",scope:s)
                        if input {
                            let t=try await s.trace(channel:1)
                            guard try RangeControl.timebase(t,channel:1,millivolts:scopeScale)==us,
                                t.scale.enabled,t.scale.running,t.samples.count==15000,
                                !t.samples.contains(0),!t.samples.contains(255) else { throw ScopeFailure("Check CH1 trace.") }
                            try log.save("\(code)-\(n).bin",Data(t.samples))
                        }
                        if n==1 {try await Task.sleep(for:.milliseconds(hz<=40 ? 620 : 200))}
                    }
                    try await verifyScope(s,us:us)
                    try rigol.verify(rigol.read(.one),set,enabled:true)
                    try rigol.off(.one)
                    try rigol.confirmOff(.two)
                    log.note("Both OFF after \(code).")
                    climbing=try assess(log,code:code)
                    if !climbing {log.note("Stop increase at \(code).")}
                    try Task.checkCancellation()
                }
            }
        } catch {
            try rigol.off(.one)
            try rigol.confirmOff(.two)
            log.note("Both OFF on stop.")
            throw error
        }
        try rigol.apply(AudioSweep.sine(1000),to:.one)
        let after=try rigol.read()
        try log.generator("after",after)
        guard after.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Check switches.")}
        try await RangeControl.set(s,us:250,log:log,millivolts:scopeScale)
        try await log.screen("off",scope:s)
        await s.disconnect()
    }
}
