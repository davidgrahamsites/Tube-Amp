import Foundation

enum SweepEvent: Sendable {
    case status(String)
    case point(SweepLevel)
    case off
}

enum SequenceDriver {
    static let frequencies: [Double] = [20,25,31.5,40,50,63,80,100,125,160,200,250,315,400,500,630,800,1000,1250,1600,2000,2500,3150,4000,5000,6300,8000,10000,12500,16000,20000]

    // The DG1022 accepts integer Hz. Preserve the single half-hertz step.
    static func frequencyField(_ hz: Double) -> String {
        hz.rounded() == hz ? String(Int(hz)) : String(hz)
    }

    static func run(_ scope: ScopeSession, path: String, saveLog: Bool = false,
                    event: @escaping @Sendable (SweepEvent) async -> Void = { _ in }) async throws {
        let log = try Record(path, saveLog: saveLog)
        let initialUS = try RangeControl.timebase(await scope.trace(channel: 1))
        do {
            try await drive(scope, log: log, event: event)
        } catch {
            log.note("Stopped. " + error.localizedDescription)
            if !(error is ShutdownFailure) {
                await Task { try? await RangeControl.set(scope, us: initialUS) }.value
            }
            throw error
        }
        await event(.status("Restoring the scope timebase…"))
        try await RangeControl.set(scope, us: initialUS)
        try await Task.sleep(for: .milliseconds(1200))
        try await log.screen("off", scope: scope)
    }

    private static func drive(_ scope: ScopeSession, log: Record,
                              event: @escaping @Sendable (SweepEvent) async -> Void) async throws {
        let port = try RigolPort()
        let rigol = try Rigol(port)
        defer {
            do { try RigolDisplay.release(port); log.note("Sent local control.") }
            catch { log.note("Local control unconfirmed. Check View/Local.") }
        }
        try port.send("DISPLAY ON")
        let initial = try rigol.read()
        try log.generator("before", initial)
        guard !initial.contains(where: { $0.outputOn }) else { throw ScopeFailure("Check the active output.") }
        try rigol.checkContinuous(.one)
        try await RangeControl.set(scope, us: 25000, log: log)
        let baseline = try await log.screen("baseline", scope: scope)
        do { try ScreenMeter.checkSetup(baseline) }
        catch {
            try await scope.press(.measure)
            try await Task.sleep(for: .milliseconds(800))
            let menu = try await log.screen("measure", scope: scope)
            try ScreenMeter.checkSetup(menu)
        }
        try Task.checkCancellation()
        let start = AudioSweep.sine(frequencies[0])
        try rigol.apply(start, to: .one)
        try rigol.confirmOff(.two)
        do {
            try rigol.start(start, on: .one)
            for (i, hz) in frequencies.enumerated() {
                try Task.checkCancellation()
                await event(.status("Measuring \(hz.formatted()) Hz"))
                let label = String(format: "%02d", i+1)
                let settings = AudioSweep.sine(hz)
                guard settings.valid, (20...20000).contains(hz) else { throw ScopeFailure("Invalid test frequency.") }
                if i != 0 { try port.send("FREQ \(frequencyField(hz))") }
                try port.send("DISPLAY ON")
                let us = RangeControl.target(hz)
                try await RangeControl.set(scope, us: us, log: log)
                try await Task.sleep(for: .milliseconds(780))
                var actual = try rigol.read(.one)
                if actual.frequencyHz != hz {
                    // Reissue only a missed tone, never ON. Check every other value first.
                    try rigol.verify(actual, AudioSweep.sine(actual.frequencyHz), enabled: true)
                    try rigol.confirmOff(.two)
                    try log.generator(label + "-rejected", [actual])
                    try Task.checkCancellation()
                    try port.send("FREQ \(frequencyField(hz))")
                    try await Task.sleep(for: .milliseconds(950))
                    actual = try rigol.read(.one)
                }
                try log.generator(label, [actual])
                try rigol.verify(actual, settings, enabled: true)
                for n in 1...3 {
                    try await recordPair(scope, log: log, key: "\(label)-\(n)", hz: hz, us: us)
                }
                try rigol.verify(rigol.read(.one), settings, enabled: true)
                try rigol.confirmOff(.two)
                let point = try SweepPoint.load(log.folder, index: i)
                await event(.point(SweepLevel(hz: hz, mv: point.mean)))
                log.note("Recorded \(label) \(hz) Hz")
            }
        } catch {
            log.note("Stopping. \(error.localizedDescription)")
            try shutdown(rigol, log: log)
            log.note("Rigol CH1 OFF verified on stop.")
            await event(.off)
            throw error
        }
        try shutdown(rigol, log: log)
        log.note("Rigol CH1 OFF verified.")
        await event(.off)
        try rigol.apply(AudioSweep.sine(1000), to: .one)
        let final = try rigol.read()
        try log.generator("after", final)
        guard final.allSatisfy({ !$0.outputOn }) else { throw ScopeFailure("Check the Rigol outputs.") }
    }

    // The frequency row can lag the trace by one LCD frame. Save the rejected pair
    // separately and take a new pair. Never copy a later screen onto an old trace.
    private static func recordPair(_ scope: ScopeSession, log: Record, key: String,
                                   hz: Double, us: Int) async throws {
        for attempt in 1...3 {
            try await Task.sleep(for: .milliseconds(attempt == 1 ? 280 : 850))
            let frame = try await freshTrace(scope)
            guard try RangeControl.timebase(frame) == us else { throw ScopeFailure("Scope scale changed.") }
            let screen = try await log.screenData(scope: scope)
            let data = Data(frame.samples)
            do {
                _ = try SweepRead(target: hz, screen: screen, samples: data)
            } catch {
                let rejected = "\(key)-rejected-\(attempt)"
                try log.save(rejected + ".bin", data)
                try log.save(rejected + ".png", screen)
                log.note("\(rejected) \(error.localizedDescription)")
                if attempt == 3 { throw error }
                continue
            }
            try log.save(key + ".bin", data)
            log.note("\(key) \(us) us/div, \(frame.samples.count) samples, codes \(frame.samples.min()!)...\(frame.samples.max()!)")
            try log.save(key + ".png", screen)
            log.note(key + ".png")
            return
        }
    }

    private struct ShutdownFailure: LocalizedError {
        let errorDescription: String?
    }

    private static func shutdown(_ rigol: Rigol, log: Record) throws {
        do {
            try rigol.off(.one) { attempt in
                log.note("CH1 OFF not confirmed. Sending OFF again. Attempt \(attempt) of 3.")
            }
        } catch {
            throw ShutdownFailure(errorDescription: "CH1 OFF unconfirmed. Check the Rigol now. " + error.localizedDescription)
        }
    }

    static func freshTrace(_ s: ScopeSession, channel: UInt8 = 1) async throws -> WaveTrace {
        for attempt in 0...4 {
            do {
                let f = try await s.trace(channel: channel)
                let span = Int(f.samples.max()!) - Int(f.samples.min()!)
                if (42...190).contains(span), f.samples.count == 15000 { return f }
            } catch let e as ScopeFailure {
                guard attempt < 4 else { throw e }
                let id = try await s.connect()
                guard id.hasPanel else { throw e }
            }
            try await Task.sleep(for: .milliseconds(430))
        }
        throw ScopeFailure("No settled CH\(channel) waveform.")
    }
}
