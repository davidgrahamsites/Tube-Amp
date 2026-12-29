import Foundation

enum RunUpdate: Sendable {
    case stage(String)
    case trace(WaveTrace)
    case meter(SupplyReading)
    case progress(Int)
}

// One run owns its open ports until cleanup finishes. Retain the handles on errors
// so both OFF commands can still be attempted, even if a readback fails.
actor AutomatedRun {
    private let scope: any Instrument
    private let openRigol: @Sendable () throws -> Rigol
    private let openInstek: @Sendable (String) throws -> Instek
    private let report: @Sendable (RunUpdate) -> Void
    private var rigol: Rigol?
    private var instek: Instek?
    private var signalOwned: BenchChannel?
    private var powerOwned = false
    private var used = false
    private var index = 0
    private var nextSignalCheck = ContinuousClock.now
    private var nextMeter = ContinuousClock.now

    init(scope: any Instrument = ScopeSession(),
         rigol: @escaping @Sendable () throws -> Rigol = { try Rigol(RigolPort()) },
         instek: @escaping @Sendable (String) throws -> Instek = { try Instek(InstekPort(path: $0)) },
         report: @escaping @Sendable (RunUpdate) -> Void = { _ in }) {
        self.scope = scope
        openRigol = rigol
        openInstek = instek
        self.report = report
    }

    func execute(_ plan: RunPlan, port: String, folder: URL, echo: Bool = false) async throws {
        guard !used else { throw ScopeFailure("Create a new run.") }
        used = true
        try plan.validate()
        let log = try BenchLog(folder, echo: echo)
        defer { try? log.file?.close() }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(plan).write(to: folder.appendingPathComponent("plan.json"), options: .withoutOverwriting)
        var reason: String?
        do {
            try await checkInputs(plan, port: port, log: log)
            try await steps(plan, log: log)
            try Task.checkCancellation()
        } catch {
            reason = error is CancellationError ? "Stopped" : error.localizedDescription
        }
        report(.stage("Closing run…"))
        let failures = shutdown()
        if plan.scopeChannel != nil { await scope.disconnect() }
        rigol = nil
        instek = nil
        if !failures.isEmpty {
            reason = "OFF unconfirmed. Check \(failures.joined(separator: " and ")) now. " + (reason ?? "")
        }
        let result = reason ?? (plan.active ? "Complete. Requested outputs confirmed OFF." : "Complete. Read only.")
        try log.append(result, instrument: "Run", index: index)
        if let reason { throw ScopeFailure(reason) }
        report(.stage(result))
    }

    private func checkInputs(_ plan: RunPlan, port: String, log: BenchLog) async throws {
        try Task.checkCancellation()
        report(.stage("Checking instruments and starting states…"))
        if let ch = plan.scopeChannel {
            _ = try await scope.connect()
            let first = try await scope.trace(channel: UInt8(ch.rawValue))
            report(.trace(first))
        }
        if let signal = plan.signal {
            let driver = try openRigol()
            let initial = try driver.read()
            try log.append(initial, instrument: "DG1022 before", index: 0)
            guard initial.allSatisfy({ !$0.outputOn }) else { throw ScopeFailure("A Rigol output was already on. Run cancelled.") }
            try driver.checkContinuous(signal.channel)
            rigol = driver
        }
        if plan.signal == nil, plan.usesRigol { rigol = try openRigol() }
        if plan.usesInstek {
            let driver = try openInstek(port)
            let initial = try driver.read()
            try log.append(initial, instrument: "GPD-3303S before", index: 0)
            guard plan.supply == nil || (initial.output == "Off" && initial.tracking == "Independent") else {
                throw ScopeFailure("Instek must start OFF in Independent mode. Run cancelled.")
            }
            instek = driver
        }
        try Task.checkCancellation()
    }

    private func steps(_ plan: RunPlan, log: BenchLog) async throws {
        let tones = plan.signal?.tones ?? []
        if let supply = plan.supply, let instek {
            report(.stage("Setting both current limits and voltages…"))
            try instek.prepare(supply)
        }
        for step in 0..<plan.steps {
            try Task.checkCancellation()
            let tone = tones.isEmpty ? nil : tones[step]
            report(.stage("Step \(step + 1) of \(plan.steps)  ·  " + (tone.map { "\($0.hz) Hz" } ?? "Capture")))
            if let tone, let signal = plan.signal, let rigol {
                try rigol.apply(tone, to: signal.channel)
                try rigol.checkContinuous(signal.channel)
            }
            try Task.checkCancellation()
            if step == 0, let supply = plan.supply, let instek {
                powerOwned = true
                try instek.start(supply)
            }
            try Task.checkCancellation()
            if let tone, let signal = plan.signal, let rigol {
                signalOwned = signal.channel
                try rigol.start(tone, on: signal.channel)
                try checkSignal(signal, tone, log: log, point: index + 1)
            }
            try await pause(plan.settleMS, plan: plan, tone: tone, log: log)
            for sample in 0..<plan.readingsPerStep {
                if sample > 0 { try await pause(plan.intervalMS, plan: plan, tone: tone, log: log) }
                try Task.checkCancellation()
                let point = index + 1
                if let ch = plan.scopeChannel {
                    let trace = try await scope.trace(channel: UInt8(ch.rawValue))
                    try log.trace(trace, index: point)
                    report(.trace(trace))
                }
                try meter(plan, log: log, point: point)
                if let tone, let signal = plan.signal, .now >= nextSignalCheck {
                    try checkSignal(signal, tone, log: log, point: point)
                }
                if plan.signal == nil, let rigol, point == 1 || .now >= nextSignalCheck {
                    try log.append(rigol.read(), instrument: "DG1022", index: point)
                    nextSignalCheck = .now + .seconds(5)
                }
                index = point
                report(.progress(index))
            }
            if step + 1 < plan.steps, let ch = signalOwned, let rigol {
                try rigol.off(ch)
                signalOwned = nil
                try log.append("OFF", instrument: "DG1022 " + ch.label, index: index)
            }
        }
    }

    private func checkSignal(_ signal: SignalPlan, _ tone: ToneSettings, log: BenchLog, point: Int) throws {
        guard let rigol else { return }
        let value = try rigol.read(signal.channel)
        try log.append(value, instrument: "DG1022", index: point)
        try rigol.verify(value, tone, enabled: true)
        nextSignalCheck = .now + .seconds(5)
    }

    private func meter(_ plan: RunPlan, log: BenchLog, point: Int) throws {
        guard let instek else { return }
        try Task.checkCancellation()
        let value = try instek.read()
        try log.append(value, instrument: "GPD-3303S", index: point)
        report(.meter(value))
        if let power = plan.supply { try instek.verify(value, power, enabled: true) }
        nextMeter = .now + .milliseconds(250)
    }

    private func pause(_ ms: Int, plan: RunPlan, tone: ToneSettings?, log: BenchLog) async throws {
        let until = ContinuousClock.now + .milliseconds(ms)
        while ContinuousClock.now < until {
            try Task.checkCancellation()
            if instek != nil, ContinuousClock.now >= nextMeter, until - .now > .seconds(1) {
                try meter(plan, log: log, point: index)
            }
            if let tone, let signal = plan.signal, ContinuousClock.now >= nextSignalCheck {
                try checkSignal(signal, tone, log: log, point: index)
            }
            try await Task.sleep(until: min(until, ContinuousClock.now + .milliseconds(200)), clock: .continuous)
        }
    }

    private func shutdown() -> [String] {
        var failed = Set<String>()
        if let ch = signalOwned {
            do { try rigol?.issueOff(ch) } catch { failed.insert("Rigol") }
        }
        if powerOwned {
            do { try instek?.issueOff() } catch { failed.insert("Instek") }
        }
        if let ch = signalOwned {
            do { try rigol?.confirmOff(ch) } catch { failed.insert("Rigol") }
        }
        if powerOwned {
            do { try instek?.confirmOff() } catch { failed.insert("Instek") }
        }
        return failed.sorted()
    }
}
