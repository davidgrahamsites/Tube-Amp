import Foundation
import Observation
import AppKit

@MainActor @Observable final class SweepModel {
    var count = 1
    private(set) var running = false
    private(set) var stopping = false
    private(set) var failed = false
    private(set) var status = "Ready for a direct CH1 connection"
    private(set) var pass = 0
    private(set) var points = [SweepLevel]()
    private(set) var finished = [[SweepLevel]]()
    private(set) var folder: URL?
    private(set) var history = SweepArchive.history()
    private(set) var reference = [SweepLevel]()
    private(set) var referenceURL: URL?
    private(set) var selected: Int?
    private var off = false

    var current: [SweepLevel] {
        if let selected, finished.indices.contains(selected) { return finished[selected] }
        return points
    }
    var completed: Int { finished.count * 31 + (pass > finished.count ? points.count : 0) }
    var spread: Double? {
        guard finished.count > 1 else { return nil }
        return finished[0].indices.map { i in
            let values = finished.map { $0[i].mv }
            return values.max()! - values.min()!
        }.max()
    }
    var difference: Double? {
        guard !reference.isEmpty, !current.isEmpty else { return nil }
        return zip(current, reference).map { abs($0.mv - $1.mv) }.max()
    }

    init() { choose(history.first) }
    func choose(_ url: URL?) {
        guard !running else { return }
        do {
            reference = try url.map { try SweepSummary.levels($0.appendingPathComponent("sweep.csv")) } ?? []
            referenceURL = url
            if failed && folder == nil { failed = false; status = "Ready" }
        } catch {
            reference = []
            referenceURL = nil
            failed = true
            status = error.localizedDescription
        }
    }
    func select(_ index: Int?) { selected = index }
    func stop() {
        guard running else { return }
        stopping = true
        status = "Stopping and checking CH1…"
        RunGuard.job?.cancel()
    }

    private func update(_ event: SweepEvent) {
        switch event {
        case .status(let detail): if !stopping { status = detail }
        case .point(let point): points.append(point)
        case .off: off = true
        }
    }

    func start(_ feed: LiveFeed, _ instruments: InstrumentState) {
        guard !running, RunGuard.job == nil, !feed.panelBusy, !instruments.rigol.busy, (1...4).contains(count) else { return }
        let live = feed.live
        let mode = feed.mode
        let wasConnected = feed.identity != nil
        running = true
        stopping = false
        failed = false
        folder = nil
        points = []
        selected = nil
        finished = []
        pass = 0
        status = "Reserving USB ports…"
        let total = count
        RunGuard.job = Task {
            defer { running = false; stopping = false; RunGuard.job = nil }
            if wasConnected { await feed.disconnect() }
            await instruments.rigol.release()
            let scope = ScopeSession()
            do {
                let id = try await scope.connect()
                guard id.hasPanel else { throw ScopeFailure("Connect the SDS1062CM in Computer mode.") }
                for number in 1...total {
                    try Task.checkCancellation()
                    pass = number
                    points = []
                    off = false
                    status = "Checking scope and generator…"
                    let destination = try SweepArchive.makeFolder(number: number)
                    folder = destination
                    try await SequenceDriver.run(scope, path: destination.appendingPathComponent("readings").path,
                                                 saveLog: true) { [weak self] event in
                        await self?.update(event)
                    }
                    let report = try await Task.detached { try SweepArchive.export(destination) }.value
                    points = report.map { SweepLevel(hz: $0.hz, mv: $0.mean) }
                    finished.append(points)
                    history = SweepArchive.history()
                }
                status = "Complete. Both Rigol outputs are OFF."
            } catch {
                let reason = error is CancellationError ? "Stopped." : error.localizedDescription
                failed = true
                status = reason + (off ? " CH1 OFF verified." : " Check the Rigol output.")
            }
            await scope.disconnect()
            if wasConnected {
                await Task { @MainActor in
                    await feed.connect()
                    feed.select(mode)
                    if live { feed.start() }
                }.value
            }
        }
    }
}
