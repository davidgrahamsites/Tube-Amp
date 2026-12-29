import Foundation
import Dispatch

// Loose return transformer only. Keep the fitted load and the single CH1 probe fixed.
@main enum InputLevels {
    static let repeatTop = ["--repeat-top","--preview-top"].contains(CommandLine.arguments.dropFirst().first ?? "")
    static let zoom = repeatTop || ["--range-check","--preview-range"].contains(CommandLine.arguments.dropFirst().first ?? "")
    static let scale = zoom ? 50 : 100
    static let blocks = zoom ? [(250,repeatTop ? [0,100,200,350,358,350,200,0] : [0,50,100,200,300,350,0])] : [
        (250,[0,100,150,200,250,300,330,350,358,300,200,100,0]),
        (1000,[0,100,200,300,350,358,200,0])
    ]
    static var plan: String {
        var text = "step,hz,us_per_div,set_mVpp\n"
        var n=0
        for (us,levels) in blocks {
            for mv in levels {
                n+=1
                text+=String(format:"%02d,1000,%d,%d\n",n,us,mv)
            }
        }
        return text
    }
    @MainActor static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        guard args.count == 2, ["--input-levels","--range-check","--repeat-top"].contains(args[0]) else { print(plan); return }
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
        catch { print("Stopped.",error.localizedDescription); exit(1) }
    }
    // Input fundamental in RMS codes. Use amplitude tracking as a contact and range check.
    static func rms(_ samples:[UInt8],_ us:Int) -> Double {
        var x=0.0, y=0.0
        let omega=2*Double.pi*Double(12*us)/1000/Double(samples.count)
        for (i,v) in samples.enumerated() {
            let t=omega*Double(i)
            x += Double(v)*cos(t)
            y += Double(v)*sin(t)
        }
        return sqrt(2)*hypot(x,y)/Double(samples.count)
    }
    @MainActor static func acquire(_ s:ScopeSession,_ log:Record,_ code:String,_ us:Int,_ mv:Int) async throws -> Double {
        // Force a panel refresh after changing the source. Archive the settling trace separately.
        try await log.screen(code+"-settle",scope:s)
        try await Task.sleep(for:.milliseconds(340))
        let warm=try await s.trace(channel:1)
        try log.save(code+"-settle.bin",Data(warm.samples))
        guard !warm.samples.contains(0), !warm.samples.contains(255) else {throw ScopeFailure("CH1 at raw limit while settling.")}
        log.note("Settling \(code) RMS codes \(rms(warm.samples,us))")
        var amps=[Double]()
        var seen=Set<Data>()
        for i in 1...12 {
            try Task.checkCancellation()
            try await Task.sleep(for:.milliseconds(190))
            let t=try await s.trace(channel:1)
            guard try RangeControl.timebase(t,channel:1,millivolts:scale)==us,
                  t.scale.enabled,t.scale.running,t.samples.count==15000 else {throw ScopeFailure("Scope settings changed.")}
            let data=Data(t.samples)
            let name=String(format:"%@-%02d.bin",code,i)
            try log.save(name,data)
            if !seen.insert(data).inserted {log.note("Duplicate "+name);continue}
            guard !data.contains(255),!data.contains(0) else {throw ScopeFailure("CH1 at raw limit.")}
            let a=rms(t.samples,us)*Double(scale)/100
            let target=Double(mv)*13.93/200
            guard mv==0 ? a<0.6 : (0.85*target...1.15*target).contains(a) && a<25.3 else {
                throw ScopeFailure("Check input tone, level and contact. RMS codes \(a)")
            }
            amps.append(a)
            if amps.count==7 {break}
        }
        guard amps.count>=5 else {throw ScopeFailure("Too few distinct captures.")}
        try await log.screen(code,scope:s)
        return amps.sorted()[amps.count/2]
    }
    @MainActor static func collect(_ path:String) async throws {
        let log=try Record(path)
        try log.save("schedule.csv",Data(plan.utf8))
        let s=ScopeSession()
        let id=try await s.connect()
        guard id.hasPanel else {throw ScopeFailure("Unexpected scope.")}
        let port=try RigolPort()
        let rigol=try Rigol(port)
        defer { do { try RigolDisplay.release(port) } catch {log.note("Check LOCAL.")} }
        let initial=try rigol.read()
        try log.generator("before",initial)
        guard initial.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Unexpected live output.")}
        try rigol.checkContinuous(.one)
        if zoom {
            try await RangeControl.set(s,us:250,log:log,millivolts:100)
            try await s.press(.v1Right)
            try await Task.sleep(for:.milliseconds(800))
            try await log.screen("range",scope:s)
        }
        let deadline=ContinuousClock.now.advanced(by:.seconds(300))
        var step=0
        do {
            for (us,levels) in blocks {
                try rigol.confirmOff(.one)
                try await RangeControl.set(s,us:us,log:log,millivolts:scale)
                var last=0, lastRMS=0.0
                for mv in levels {
                    step+=1
                    let code=String(format:"%02d",step)
                    try Task.checkCancellation()
                    guard ContinuousClock.now<deadline, (0...(zoom && !repeatTop ? 350 : 358)).contains(mv) else {throw ScopeFailure("Test limit.")}
                    if last>0 && mv>last && lastRMS*Double(mv)/Double(last)>25.06 {throw ScopeFailure("Projected level above target.")}
                    try rigol.confirmOff(.two)
                    let set=ToneSettings(wave:.sine,hz:1000,vpp:Double(mv)/1000,highZ:true)
                    if mv>0 {
                        try rigol.apply(set,to:.one)
                        try rigol.start(set,on:.one)
                    } else {try rigol.confirmOff(.one)}
                    try await Task.sleep(for:.milliseconds(730))
                    let state=try rigol.read()
                    guard !state[1].outputOn,!state[0].outputOn || mv>0 else {throw ScopeFailure("Unexpected live output.")}
                    if mv>0 {try rigol.verify(state[0],set,enabled:true)}
                    try log.generator(code,state)
                    lastRMS=try await acquire(s,log,code,us,mv)
                    if mv>0 {
                        try rigol.verify(rigol.read(.one),set,enabled:true)
                        try rigol.off(.one)
                    }
                    try rigol.confirmOff(.two)
                    log.note("Complete \(code) at \(mv) mVpp, \(us) us/div, \(lastRMS) RMS codes at 100 mV/div equivalent. Both OFF.")
                    last=mv
                }
            }
        } catch {
            log.note("Stopping. "+error.localizedDescription)
            try rigol.off(.one)
            try rigol.confirmOff(.two)
            log.note("Both outputs OFF on stop.")
            throw error
        }
        try rigol.apply(AudioSweep.sine(1000),to:.one)
        let final=try rigol.read()
        try log.generator("after",final)
        guard final.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Check outputs.")}
        try await RangeControl.set(s,us:250,log:log,millivolts:scale)
        if zoom {
            try await s.press(.v1Left)
            try await Task.sleep(for:.milliseconds(800))
            try await log.screen("restored",scope:s)
            try await RangeControl.set(s,us:250,log:log,millivolts:100)
        }
        try await log.screen("off",scope:s)
        await s.disconnect()
    }
}

