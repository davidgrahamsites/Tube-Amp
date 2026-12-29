import Foundation
import Observation

/// Single consumer for USB reads and one-shot panel actions. A failed key is never retried.
@MainActor
@Observable
final class LiveFeed {
    let session: any Instrument
    private(set) var identity: ScopeIdentity?
    private(set) var capture: DisplayCapture?
    private(set) var trace: WaveTrace?
    private(set) var mode = ViewMode.screen
    private(set) var rate: Double?
    private(set) var receivedDate: Date?
    private(set) var lastChange: ContinuousClock.Instant?
    private(set) var received: ContinuousClock.Instant?
    private(set) var frameNumber = 0
    private(set) var live = false
    private(set) var busy = false
    private(set) var retry = 0
    private(set) var pending: PanelKey?
    // A highlight only. Never promote this to a pending USB action.
    private(set) var menuPreview: PanelKey?
    private(set) var refreshingMenu = false
    private(set) var menuDate: Date?
    @ObservationIgnored private var idleWait: Task<Void, Error>?
    private var queuedAt = ContinuousClock.now
    private(set) var sending = false
    private(set) var report = ""
    var showsReport = false
    var status = "Connect to the rear USB Device port."
    var commandWarning: String?
    private var linked = false
    private(set) var generation = 0
    private let backoff: Duration

    init(session: any Instrument = ScopeSession(), backoff: Duration = .milliseconds(500)) {
        self.session = session
        self.backoff = backoff
    }

    func connect() async {
        guard !busy, identity == nil else { return }
        busy = true
        defer { busy = false }
        status = "Looking for a Siglent USB instrument…"
        let attempt = generation
        do {
            let result = try await session.connect()
            guard attempt == generation else {
                await session.disconnect()
                status = "Disconnected."
                return
            }
            identity = result
            linked = true
            mode = identity?.hasPanel == true ? .ch1 : .screen
            status = "Connected. Start Live to view the scope screen."
        } catch {
            report = await session.scan()
            guard attempt == generation else { return }
            status = error.localizedDescription
            showsReport = true
        }
    }

    func scan() async {
        guard !busy, !live else { return }
        busy = true
        let attempt = generation
        report = await session.scan()
        busy = false
        showsReport = attempt == generation
    }

    func disconnect() async {
        guard !busy else { return }
        busy = true
        stop()
        linked = false
        await session.disconnect()
        identity = nil
        clearFrame()
        frameNumber = 0
        commandWarning = nil
        status = "Disconnected."
        busy = false
    }

    private func clearFrame() {
        discardMenu()
        refreshingMenu = false
        trace = nil
        received = nil
        receivedDate = nil
        lastChange = nil
        rate = nil
    }

    func select(_ newMode: ViewMode) {
        guard newMode != mode, identity?.hasPanel == true, !panelBusy else { return }
        mode = newMode
        clearFrame()
        idleWait?.cancel()
        commandWarning = nil
        status = live ? "Switching view…" : "Start Live to update."
    }

    func start() {
        guard identity != nil, !live, !busy else { return }
        generation &+= 1
        clearFrame()
        retry = 0
        status = "Reading the scope display…"
        live = true
    }

    func stop() {
        if sending { commandWarning = "Key interrupted. Check the scope before trying again." }
        generation &+= 1
        live = false
        pending = nil
        menuPreview = nil
        refreshingMenu = false
        idleWait?.cancel()
        retry = 0
        sending = false
        status = "Live capture paused."
    }

    func fresh(at now: ContinuousClock.Instant = .now) -> Bool {
        guard live, retry == 0, let received else { return false }
        return now - received < (mode == .screen ? .seconds(4) : .seconds(1))
    }

    var panelBusy: Bool { pending != nil || sending || refreshingMenu || busy }
    var canPress: Bool { linked && identity?.hasPanel == true && !panelBusy && fresh() }

    // Fast mode borrows the USB connection for one snapshot on demand.
    // Don't replace the waveform, its timestamp, the CSV, or the selected channel.
    func showMenu() {
        guard mode != .screen, canPress else { return }
        refreshingMenu = true
        menuPreview = nil
        status = "Reading scope menu…"
        idleWait?.cancel()
    }

    func hideMenu() {
        guard mode != .screen, !panelBusy else { return }
        discardMenu()
    }

    private func discardMenu() {
        capture = nil
        menuDate = nil
        menuPreview = nil
    }

    private func updateMenu(_ result: DisplayCapture) {
        capture = result
        menuDate = .now
    }

    func enabled(_ key: PanelKey) -> Bool {
        guard canPress else { return false }
        if mode != .screen && capture == nil { return true }
        return ScopeMenuLayout.available(key, in: capture?.menuPixels)
    }

    func enqueue(_ key: PanelKey) {
        guard canPress else { return }
        if key.needsMenu && mode != .screen && capture == nil {
            showMenu()
            menuPreview = key
            return
        }
        if !enabled(key) {
            commandWarning = "No visible menu option. Open a scope menu first."
            return
        }
        menuPreview = nil
        commandWarning = nil
        queuedAt = .now
        pending = key
        idleWait?.cancel()
    }

    // A user action can wake the poller, but never interrupt a USB transfer
    // or the settling delay after a knob turn.
    private func waitForPoll(until deadline: ContinuousClock.Instant) async {
        guard pending == nil, !refreshingMenu, deadline > .now else { return }
        let wait = Task { try await Task.sleep(until: deadline, clock: .continuous) }
        idleWait = wait
        await withTaskCancellationHandler {
            _ = await wait.result
        } onCancel: {
            wait.cancel()
        }
        if idleWait == wait { idleWait = nil }
    }

    // Acknowledgement is not a menu result. Read at most one additional
    // display if the first image still shows the original page.
    private func readDisplay(after key: PanelKey?, run: Int) async throws -> DisplayCapture {
        let result = try await session.capture()
        guard live, generation == run, !Task.isCancelled else { throw CancellationError() }
        guard let key, !key.adjustsTrace, let old = capture?.menuPixels,
              ScopeMenuLayout.sameResult(for: key, old, result.menuPixels) else { return result }
        status = "Checking \(key.name) result…"
        try await Task.sleep(for: .milliseconds(100))
        guard live, generation == run else { throw CancellationError() }
        let checked = try await session.capture()
        guard live, generation == run, !Task.isCancelled else { throw CancellationError() }
        if ScopeMenuLayout.sameResult(for: key, old, checked.menuPixels) {
            commandWarning = "\(key.name) sent · menu unchanged. Check the scope."
        }
        return checked
    }

    func monitor() async {
        guard live, let expected = identity else { return }
        let run = generation
        let token = ProcessInfo.processInfo.beginActivity(
            options: .userInitiatedAllowingIdleSystemSleep, reason: "Read the live USB scope display")
        defer { ProcessInfo.processInfo.endActivity(token) }
        func active() -> Bool { live && generation == run && !Task.isCancelled }
        var window = ContinuousClock.now
        var count = 0
        var previousMode = mode
        while active() {
            var action: PanelKey?
            var acknowledged = false
            let requested = mode
            do {
                if !linked {
                    let candidate = try await session.connect()
                    guard active() else { return }
                    guard expected == candidate else {
                        throw ScopeFailure("Different scope detected. Reconnect manually to switch units.")
                    }
                    linked = true
                }
                action = pending
                if let key = action {
                    pending = nil
                    guard fresh(), ContinuousClock.now - queuedAt < .seconds(4) else {
                        commandWarning = "Screen expired. Key cancelled."
                        continue
                    }
                    // A physical button may have changed the page since the last snapshot.
                    if key.needsMenu {
                        refreshingMenu = true
                        status = "Checking scope menu…"
                        let started = ContinuousClock.now
                        let checked = try await session.capture()
                        guard active() else { return }
                        if !ScopeMenuLayout.available(key, in: checked.menuPixels)
                            || !ScopeMenuLayout.sameLabels(checked.menuPixels, capture?.menuPixels)
                            || .now - started >= .seconds(2) || .now - queuedAt >= .seconds(4) {
                            action = nil
                            commandWarning = "Menu changed or expired. No key sent."
                        }
                        updateMenu(checked)
                        refreshingMenu = false
                    }
                }
                if let key = action {
                    sending = true
                    status = "Sending \(key.name)…"
                    try await session.press(key)
                    guard active() else { return }
                    acknowledged = true
                    // USB acknowledgement can precede the LCD redraw. An immediate
                    // request on this unit sometimes returns the previous menu.
                    refreshingMenu = mode != .screen && !key.adjustsTrace
                    status = "Updating after \(key.name)…"
                    try await Task.sleep(for: .milliseconds(key.adjustsTrace ? 220 : 380))
                    guard active() else { return }
                }
                if refreshingMenu {
                    status = "Reading scope menu…"
                    let result = try await readDisplay(after: action, run: run)
                    guard active() else { return }
                    updateMenu(result)
                    refreshingMenu = false
                }
                let reading = mode
                if previousMode != reading || retry > 0 {
                    previousMode = reading
                    window = .now
                    count = 0
                    rate = nil
                }
                let begin = ContinuousClock.now
                if let channel = reading.channel {
                    let result = try await session.trace(channel: channel)
                    guard active() else { return }
                    guard reading == mode else { continue }
                    if result.samples != trace?.samples { lastChange = .now }
                    trace = result
                } else {
                    let result = try await readDisplay(after: action, run: run)
                    guard active() else { return }
                    guard reading == mode else { continue }
                    if pending?.needsMenu == true, let capture,
                       !fresh() || !ScopeMenuLayout.sameLabels(capture.menuPixels, result.menuPixels) {
                        pending = nil
                        commandWarning = "Menu changed or expired. Check the row and press again."
                    }
                    if result.bytes != capture?.bytes { lastChange = .now }
                    capture = result
                }
                received = .now
                receivedDate = .now
                frameNumber &+= 1
                count += 1
                let elapsed = (ContinuousClock.now - window).components
                if elapsed.seconds >= 1 {
                    rate = Double(count) / (Double(elapsed.seconds) + Double(elapsed.attoseconds) / 1e18)
                    window = .now
                    count = 0
                }
                sending = false
                retry = 0
                status = refreshingMenu ? "Reading scope menu…" : ""
                let nextRead = reading == .screen
                    ? max(begin + .milliseconds(750), ContinuousClock.now + .milliseconds(60))
                    : begin + .milliseconds(65)
                await waitForPoll(until: nextRead)
            } catch let unavailable as TraceUnavailable {
                guard active() else { return }
                guard requested == mode else { continue }
                pending = nil
                sending = false
                mode = .screen
                clearFrame()
                commandWarning = unavailable.localizedDescription
            } catch {
                guard active() else { return }
                menuPreview = nil
                let menuReadFailed = refreshingMenu
                refreshingMenu = false
                if mode != .screen { discardMenu() }
                if let action, sending {
                    commandWarning = acknowledged
                        ? "\(action.name) received. Result unreadable. Check the scope."
                        : "\(action.name) unconfirmed. Check the scope before trying again."
                } else if action != nil || pending != nil {
                    commandWarning = "Key cancelled on connection loss."
                } else if menuReadFailed {
                    commandWarning = "Menu unavailable. Read it again when Live resumes."
                }
                pending = nil
                sending = false
                linked = false
                retry = min(retry + 1, 99)
                status = error.localizedDescription
                await session.disconnect()
                guard active() else { return }
                let pause = backoff * (1 << min(retry - 1, 4))
                do { try await Task.sleep(for: pause) } catch { return }
            }
        }
    }
}
