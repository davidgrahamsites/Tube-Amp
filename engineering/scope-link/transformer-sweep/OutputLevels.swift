import Foundation
import Dispatch

// P1 and B+ with both ground clips on 0. Never combine asynchronous raw records.
@main enum OutputLevels {
    static let wide = ["--wide","--preview-wide"].contains(CommandLine.arguments.dropFirst().first ?? "")
    static let blocks = wide ? [
        (250,[0,100,200,250,300,330,350,358,350,300,200,100,0]),
        (500,[0,200,358,200,0])
    ] : [(250,[0,50,100,150,200,250,0])]
    static var scale:String {wide ? "1 V/div" : "500 mV/div"}
    static func prepare(_ s:ScopeSession, us:Int, log:Record) async throws {
        let a=try await s.trace(channel:1)
        guard a.scale.running,a.scale.enabled,a.scale.vertical==scale,
              [250,500].contains(us),["250 µs/div","500 µs/div"].contains(a.scale.horizontal) else {
            throw ScopeFailure("Check CH1 scale.")
        }
        if a.scale.horizontal != "\(us) µs/div" {
            try await s.press(us==500 ? .timeLeft : .timeRight)
            try await Task.sleep(for:.milliseconds(850))
            try await log.screen("time-\(us)",scope:s)
        }
        for ch in [UInt8(1),2] {
            let b=try await s.trace(channel:ch)
            guard b.scale.enabled,b.scale.running,b.scale.vertical==scale,b.scale.horizontal=="\(us) µs/div" else {
                throw ScopeFailure("Check both channels before drive.")
            }
        }
    }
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
        guard args.count == 2, ["--output-levels","--wide"].contains(args[0]) else { print(plan); return }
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
    // Single-channel fundamental in RMS codes. Use amplitude tracking as a contact and range check.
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
    static func acquire(_ s:ScopeSession,_ log:Record,_ code:String,_ us:Int,_ mv:Int) async throws {
        // First raw reply after a change may belong to the last level.
        var total=0.0
        for i in 0...2 {
            for ch in [UInt8(1),2] {
                let t=try await s.trace(channel:ch)
                guard t.scale.vertical==scale, t.scale.horizontal=="\(us) µs/div",
                      t.scale.enabled,t.scale.running,t.samples.count==15000,
                      !t.samples.contains(255),!t.samples.contains(0) else {
                    throw ScopeFailure("Check both ranges and raw limits.")
                }
                let name=code+"-ch\(ch)-\(i).bin"
                try log.save(name,Data(t.samples))
                let a=rms(t.samples,us)
                log.note("\(name) \(a) RMS codes")
                if i==2 {total+=a}
            }
        }
        // An amplitude sum is a gross presence check only. Never use it for gain.
        let est=Double(mv)*(wide ? 0.101 : 0.202)
        guard mv==0 ? total<3 : total>est*0.45 && total<est*1.7 else {throw ScopeFailure("Check 1 kHz tone and probe contact.")}
        let count = mv==0 ? 2 : ([200,350,358].contains(mv) ? 5 : 3)
        for k in 1...count {
            try Task.checkCancellation()
            try await Task.sleep(for:.milliseconds(220))
            try await log.screen("\(code)-\(k)",scope:s)
        }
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
        let deadline=ContinuousClock.now.advanced(by:.seconds(510))
        var step=0
        do {
            for (us,levels) in blocks {
                try rigol.confirmOff(.one)
                try await prepare(s,us:us,log:log)
                for mv in levels {
                    step+=1
                    let code=String(format:"%02d",step)
                    try Task.checkCancellation()
                    guard ContinuousClock.now<deadline, (0...(wide ? 358 : 250)).contains(mv) else {throw ScopeFailure("Test limit.")}
                    try rigol.confirmOff(.two)
                    let set=ToneSettings(wave:.sine,hz:1000,vpp:Double(mv)/1000,highZ:true)
                    if mv>0 {
                        try rigol.apply(set,to:.one)
                        try rigol.start(set,on:.one)
                    } else {try rigol.confirmOff(.one)}
                    try await Task.sleep(for:.milliseconds(750))
                    let state=try rigol.read()
                    guard !state[1].outputOn,!state[0].outputOn || mv>0 else {throw ScopeFailure("Unexpected live output.")}
                    if mv>0 {try rigol.verify(state[0],set,enabled:true)}
                    try log.generator(code,state)
                    try await acquire(s,log,code,us,mv)
                    if mv>0 {
                        try rigol.verify(rigol.read(.one),set,enabled:true)
                        try rigol.off(.one)
                    }
                    try rigol.confirmOff(.two)
                    log.note("Complete \(code) at \(mv) mVpp, \(us) us/div. Both OFF.")
                }
            }
        } catch {
            log.note("Stopping drive.")
            try rigol.off(.one)
            try rigol.confirmOff(.two)
            log.note("Both outputs OFF on stop.")
            throw error
        }
        try rigol.apply(AudioSweep.sine(1000),to:.one)
        let final=try rigol.read()
        try log.generator("after",final)
        guard final.allSatisfy({!$0.outputOn}) else {throw ScopeFailure("Check outputs.")}
        try await prepare(s,us:250,log:log)
        try await log.screen("off",scope:s)
        await s.disconnect()
    }
}

