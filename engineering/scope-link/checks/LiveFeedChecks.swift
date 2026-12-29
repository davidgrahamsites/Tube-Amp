import Foundation
import ImageIO

/// The production polling loop calls this actor. Nothing in these checks opens a USB device.
actor TestScope: Instrument {
    enum Scenario: CaseIterable {
        case busy, stop, lostReply, swapped, stoppedChannel, steady, confirmed, screenOnly, menuCH2
        case changedBeforeWrite, stopBeforeWrite, failedResult, delayedResult, unchangedResult
    }
    let scenario: Scenario
    let image: DisplayCapture
    let changedImage: DisplayCapture
    let checking = DispatchSemaphore(value: 0)
    let resume = DispatchSemaphore(value: 0)
    private(set) var connections = 0
    private(set) var reads = 0
    private(set) var keys = [PanelKey]()
    // Number of writes already performed when each display read started.
    private(set) var captureOrder = [Int]()
    private(set) var closes = 0

    init(_ scenario: Scenario, image: DisplayCapture, changedImage: DisplayCapture? = nil) {
        self.scenario = scenario
        self.image = image
        self.changedImage = changedImage ?? image
    }

    func scan() -> String { "Fixture" }
    func connect() -> ScopeIdentity {
        connections += 1
        let changed = scenario == .swapped && connections > 1
        return ScopeIdentity(label: "Siglent test", serial: Data([changed ? 2 : 1]),
                             hasPanel: scenario != .screenOnly)
    }
    func disconnect() { closes += 1 }
    func capture() throws -> DisplayCapture {
        reads += 1
        captureOrder.append(keys.count)
        if reads == 1 && [.busy, .stop, .swapped].contains(scenario) {
            throw ScopeFailure("Display busy")
        }
        // Read 1 previews the menu. Read 2 verifies it. Reads 3 and 4 follow the acknowledgement.
        switch (scenario, captureOrder.count) {
        case (.changedBeforeWrite, 2), (.delayedResult, 4): return changedImage
        case (.stopBeforeWrite, 2):
            // Keep the synchronous mock USB read in progress until the main actor has stopped.
            checking.signal()
            guard resume.wait(timeout: .now() + 5) == .success else { throw ScopeFailure("Stop timed out") }
        case (.failedResult, 3): throw ScopeFailure("LCD read failed after acknowledgement")
        default: break
        }
        return image
    }
    func trace(channel: UInt8) throws -> WaveTrace {
        reads += 1
        if scenario == .stoppedChannel { throw TraceUnavailable(channel: channel, stopped: true) }
        var status = [UInt8](repeating: 0, count: 72)
        status[12] = 1
        status[32] = 1
        status[68] = 1
        // Tag the trace so a frame buffered before a press cannot pass the refresh check.
        return WaveTrace(samples: [UInt8(clamping: keys.count), 125, 255], scale: try TraceScale(status, channel: channel))
    }
    func press(_ key: PanelKey) throws {
        keys.append(key)
        if scenario == .lostReply { throw ScopeFailure("No acknowledgement") }
    }
}

@main @MainActor
struct LiveFeedChecks {
    static func require(_ ok: Bool, _ reason: String) throws {
        if !ok { throw ScopeFailure(reason) }
    }

    static func until(_ reason: String, _ done: () -> Bool) async throws {
        let end = ContinuousClock.now + .seconds(4)
        while !done() {
            try require(ContinuousClock.now < end, "Timeout waiting for \(reason)")
            try await Task.sleep(for: .milliseconds(5))
        }
    }

    private static func check(_ scenario: TestScope.Scenario, image: DisplayCapture, changed: DisplayCapture) async throws {
        let scope = TestScope(scenario, image: image, changedImage: changed)
        let feed = LiveFeed(session: scope, backoff: scenario == .stop ? .milliseconds(200) : .milliseconds(25))
        await feed.connect()
        if [.busy, .stop, .swapped].contains(scenario) { feed.select(.screen) }
        if scenario == .menuCH2 { feed.select(.ch2) }
        feed.start()
        feed.enqueue(.f1)
        try require(!feed.canPress && feed.pending == nil, "Accepted a key before first frame")
        let loop = Task { await feed.monitor() }
        defer { loop.cancel() }
        switch scenario {
        case .busy:
            try await until("screen recovery") { feed.fresh() }
            try checkFrame(feed, expected: image.bytes)
            try require(await scope.connections == 2, "Failed to reopen the same scope")
            try require(await scope.closes == 1, "Failed to release the busy connection")
            try require(feed.capture?.bytes == image.bytes && feed.canPress, "Recovery lost the image or panel")
            try require(!feed.fresh(at: .now + .seconds(5)), "Expired screen still fresh")
        case .stop:
            try await until("retry") { feed.retry > 0 }
            feed.stop()
            await loop.value
            try require(await scope.connections == 1, "Retried after a manual stop")
            try require(!feed.live && !feed.fresh() && !feed.canPress, "Stop left controls active")
        case .swapped:
            try await until("different serial rejected") { feed.retry >= 2 }
            try require(await scope.reads == 1, "Read from a different unit")
            try require(!feed.fresh() && !feed.canPress && feed.frameNumber == 0, "Accepted a substituted unit")
            try require(feed.identity?.serial == Data([1]), "Lost original serial")
        case .lostReply, .confirmed:
            try await until("live trace") { feed.canPress }
            let prior = feed.frameNumber
            feed.enqueue(.menu)
            feed.enqueue(.auto)
            try require(feed.pending == .menu, "Second key replaced the first")
            try await until("frame after key") { feed.frameNumber > prior && feed.canPress }
            if scenario == .lostReply {
                try require(await scope.connections == 2, "No reconnect after lost reply")
                try require(feed.commandWarning != nil, "Unconfirmed key lost its warning")
            } else {
                try require(feed.mode == .ch1 && feed.trace != nil && feed.capture != nil,
                            "Menu failed to refresh alongside CH1")
            }
            try require(await scope.keys == [.menu], "Replayed or replaced a key")
        case .stoppedChannel:
            try await until("screen fallback") { feed.capture != nil }
            try require(feed.mode == .screen && feed.trace == nil && feed.fresh(), "Stopped scope failed to fall back")
            try require(await scope.connections == 1, "Stopped acquisition forced reconnect")
        case .steady:
            try await until("first trace") { feed.fresh() }
            try checkFrame(feed, expected: Data((feed.trace?.csv ?? "").utf8))
            let first = feed.lastChange
            let number = feed.frameNumber
            try await until("repeated trace") { feed.frameNumber > number }
            try require(feed.lastChange == first && feed.fresh(), "Confused identical traces with a stale link")
            try require(!feed.fresh(at: .now + .seconds(2)), "Expired trace still fresh")
        case .screenOnly:
            try await until("screen without panel") { feed.fresh() }
            feed.enqueue(.menu)
            try require(feed.mode == .screen && !feed.canPress && feed.pending == nil, "Unsupported panel accepted a key")
        case .menuCH2:
            try await until("Fast CH2") { feed.canPress && feed.trace?.scale.channel == 2 }
            feed.showMenu()
            try require(feed.refreshingMenu && !feed.canPress && feed.trace?.scale.channel == 2,
                        "Opening the strip interrupted Fast CH2 or allowed a key")
            try await until("CH2 menu") { feed.capture?.bytes == image.bytes && feed.canPress }
            try require(feed.mode == .ch2 && feed.trace?.scale.channel == 2, "Menu displaced Fast CH2")
            try require(BenchCapture.take(from: feed) == nil, "Accepted CH2 or Fast menu")
            feed.hideMenu()
            let prior = feed.frameNumber
            try await until("CH2 after hiding menu") { feed.frameNumber > prior && feed.canPress }
            try require(feed.capture == nil && feed.mode == .ch2 && feed.trace?.scale.channel == 2,
                        "Closing the strip left a menu or changed channels")
            try require(await scope.keys.isEmpty, "Showing or hiding the strip pressed a scope button")
        case .changedBeforeWrite, .stopBeforeWrite, .failedResult, .delayedResult, .unchangedResult:
            try await checkMenuAction(scope, feed, loop)
        }
        feed.stop()
        try require(BenchCapture.take(from: feed) == nil, "Accepted a paused frame")
        loop.cancel()
        await loop.value
        await feed.disconnect()
        try require(feed.frameNumber == 0 && feed.identity == nil && !feed.fresh(), "Disconnect left stale state")
        print("PASS \(scenario)")
    }

    private static func checkMenuAction(_ scope: TestScope, _ feed: LiveFeed, _ loop: Task<Void, Never>) async throws {
        let scenario = scope.scenario
        try await until("CH1 before \(scenario)") { feed.canPress }
        feed.showMenu()
        try await until("initial menu for \(scenario)") { feed.capture?.bytes == scope.image.bytes && feed.canPress }
        let csv = "index,ch1_raw_code\n0,0\n1,125\n2,255\n"
        try require(feed.trace?.csv == csv, "Preview corrupted CH1 samples")
        let prior = feed.frameNumber
        feed.enqueue(.f1)
        try require(feed.pending == .f1, "Menu action rejected in \(scenario)")

        if scenario == .stopBeforeWrite {
            try await until("in-flight menu check") { scope.checking.wait(timeout: .now()) == .success }
            feed.stop()
            scope.resume.signal()
            await loop.value
            try require(!feed.live && !feed.canPress && feed.pending == nil, "Stop left the menu action active")
        } else {
            try await until("CH1 after \(scenario)") { feed.frameNumber > prior && feed.canPress }
            let next = feed.frameNumber
            try await until("continued polling after \(scenario)") { feed.frameNumber > next && feed.canPress }
            try require((feed.commandWarning == nil) == (scenario == .delayedResult),
                        "Incorrect warning state after \(scenario)")
        }

        let cancelled = scenario == .changedBeforeWrite || scenario == .stopBeforeWrite
        let expectedReads = cancelled ? [0, 0] : (scenario == .failedResult ? [0, 0, 1] : [0, 0, 1, 1])
        let reads = await scope.captureOrder
        try require(reads == expectedReads, "\(scenario) had unexpected menu read order \(reads)")
        try require(await scope.keys == (cancelled ? [] : [.f1]), "\(scenario) skipped, replayed or misdirected F1")
        if scenario == .changedBeforeWrite || scenario == .delayedResult {
            try require(feed.capture?.bytes == scope.changedImage.bytes, "\(scenario) kept the old page")
        }
        let expectedCSV = cancelled ? csv : "index,ch1_raw_code\n0,1\n1,125\n2,255\n"
        try require(feed.mode == .ch1 && feed.trace?.csv == expectedCSV, "\(scenario) lost CH1 CSV samples")
    }

    // Independent reference from Siglent EasyScope V300R001B03D01P11,
    // EasyDsoLib button exports and negative/positive Deltapos branches.
    private static let reference: [PanelKey: UInt8] = [
        .menu: 0x08, .ch2: 0x09, .acquire: 0x0A, .f3: 0x0D, .ch1: 0x0E,
        .force: 0x0F, .horizontal: 0x10, .ch1Push: 0x11, .auto: 0x14, .timePush: 0x15,
        .f4: 0x17, .ref: 0x18, .saveRecall: 0x19, .f2: 0x1A, .ch2Push: 0x1B,
        .trigger: 0x1C, .math: 0x1D, .defaultSetup: 0x1E, .single: 0x23, .utility: 0x24,
        .f1: 0x26, .display: 0x27, .runStop: 0x28, .f5: 0x2B, .cursor: 0x2D,
        .set50: 0x2E, .measure: 0x32, .pos1Right: 0x3E, .pos1Left: 0x47,
        .pos2Right: 0x48, .pos2Left: 0x51, .v1Left: 0x53, .v1Right: 0x5C,
        .levelRight: 0x5D, .v2Left: 0x5F, .levelLeft: 0x66, .v2Right: 0x68,
        .timeLeft: 0x87, .timeRight: 0x90, .delayRight: 0xB1, .delayLeft: 0xBA,
        .adjustRight: 0xDB, .adjustLeft: 0xE4
    ]
    private static let contextual: Set<PanelKey> = [.f1, .f2, .f3, .f4, .f5, .adjustLeft, .adjustRight]

    private static func checkKey(_ key: PanelKey, id: UInt8, image: DisplayCapture) async throws {
        let scope = TestScope(.confirmed, image: image)
        let feed = LiveFeed(session: scope)
        try require(key.rawValue == id, "Incorrect panel ID for \(key)")
        await feed.connect()
        feed.start()
        let loop = Task { await feed.monitor() }
        defer { loop.cancel() }
        try await until("Fast view before \(key)") { feed.canPress && feed.trace != nil }

        if contextual.contains(key) {
            try require(feed.capture == nil, "Expected a hidden menu before \(key)")
            feed.enqueue(key)
            try require(feed.mode == .ch1 && feed.trace != nil && feed.refreshingMenu && !feed.canPress,
                        "\(key) did not request a menu refresh alongside CH1")
            feed.enqueue(key)
            feed.enqueue(.runStop)
            try require(feed.pending == nil && !feed.sending, "Queued a blind key after \(key)")
            try await until("menu before \(key)") { feed.capture != nil && feed.canPress }
            try require(feed.mode == .ch1 && feed.trace != nil && !feed.refreshingMenu, "Menu displaced CH1")
            try require(await scope.keys.isEmpty, "Revealing the menu sent \(key)")
        }

        let prior = feed.frameNumber
        feed.enqueue(key)
        feed.enqueue(key)
        try require(feed.pending == key && !feed.canPress, "Incorrect queue state for \(key)")
        try await until("fresh frame after \(key)") { feed.frameNumber > prior && feed.canPress }
        try require(feed.mode == .ch1 && feed.trace?.scale.channel == 1 && feed.trace?.samples.first == 1,
                    "\(key) lost Fast CH1 or left its pre-press trace")
        if contextual.contains(key) || key == .menu {
            try require(feed.capture != nil && !feed.refreshingMenu, "No menu after \(key)")
            let reads = await scope.captureOrder
            try require(reads.last == 1, "Stale menu after \(key)")
            if contextual.contains(key) {
                try require(reads.starts(with: [0, 0, 1]), "Missing fresh preflight before \(key)")
            }
        }
        // Stop in the same main-actor turn as enqueue, before the loop can send again.
        feed.enqueue(key)
        feed.stop()
        feed.enqueue(key)
        try require(feed.pending == nil && !feed.canPress, "Stop failed to cancel \(key)")
        loop.cancel()
        await loop.value
        try require(await scope.keys.map(\.rawValue) == [id], "Expected one delivery of \(key)")
        await feed.disconnect()
    }

    private static func checkPanel(_ image: DisplayCapture) async throws {
        try require(Set(reference.keys) == Set(PanelKey.allCases) && Set(reference.values).count == 43,
                    "Panel definitions differ from the 43 reference IDs")
        // Each test has its own actor and polling loop, so their idle waits can overlap.
        try await withThrowingTaskGroup(of: Void.self) { group in
            for (key, id) in reference {
                group.addTask { try await checkKey(key, id: id, image: image) }
            }
            try await group.waitForAll()
        }
        print("PASS panel dispatch and stop cancellation \(reference.count)/43")
        print("PASS Fast CH1 menu preview without blind key delivery \(contextual.count)/7")
    }

    private static func checkMenuLabels() throws {
        let original = Data(repeating: 255, count: 60 * 215 * 4)
        let same = ScopeMenuLayout.sameLabels
        try require(same(original, original), "Identical menu rejected")
        let empty = Data(repeating: 0, count: original.count)
        for key in contextual {
            try require(!ScopeMenuLayout.available(key, in: empty), "Hidden menu enabled \(key)")
            try require(!ScopeMenuLayout.available(key, in: nil), "Missing menu enabled \(key)")
        }
        for (index, key) in PanelKey.softKeys.enumerated() {
            let top = (11 + index * 41) * 240
            var blank = original
            blank.resetBytes(in: top..<min(blank.count, top + 41 * 240))
            try require(!ScopeMenuLayout.available(key, in: blank), "Enabled blank row \(key)")
            try require(!same(original, blank), "Did not detect disappearing row \(key)")
            for other in PanelKey.softKeys where key != other {
                try require(ScopeMenuLayout.available(other, in: blank), "Disabled adjacent row \(other)")
            }
        }
        print("PASS blank and disappearing menu options")
        let invalid: [Data?] = [nil, Data(), Data(original.dropLast()), original + Data([0])]
        for bytes in invalid {
            try require(!same(bytes, bytes) && !same(bytes, original) && !same(original, bytes),
                        "Missing or malformed menu accepted")
        }

        func pixel(_ x: Int, _ y: Int) -> Int { (y * 60 + x) * 4 }
        var live = original
        for y in 0..<215 { live[pixel(0, y)] = 0 }
        try require(same(original, live), "Flickering left edge changed the menu")
        try require(ScopeMenuLayout.sameResult(for: .adjustRight, original, live),
                    "Plot edge flicker appeared to adjust an item")
        for y in [45, 86, 127, 168, 209] {
            live[pixel(15, y)] = 0
            try require(same(original, live), "Live value at y=\(y) changed the menu")
            try require(!ScopeMenuLayout.sameResult(for: .adjustLeft, original, live),
                        "Universal value was ignored")
        }
        for y in [4, 30, 71, 112, 153, 194] {
            var changed = live
            changed[pixel(15, y)] = 0
            try require(!same(original, changed), "Missed menu label change at y=\(y)")
        }
        print("PASS menu labels, live values and flickering edge")
    }

    // Re-encode the fixture with a single changed header pixel at LCD coordinates (275, 4).
    private static func changedMenu(_ image: DisplayCapture) throws -> DisplayCapture {
        let png = NSMutableData()
        guard let source = CGImageSourceCreateWithData(image.bytes as CFData, nil),
              let lcd = CGImageSourceCreateImageAtIndex(source, 0, nil),
              let context = CGContext(data: nil, width: 320, height: 234, bitsPerComponent: 8,
                                      bytesPerRow: 1280, space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
              let destination = CGImageDestinationCreateWithData(png, "public.png" as CFString, 1, nil)
        else { throw ScopeFailure("Could not prepare the menu fixture") }
        context.draw(lcd, in: CGRect(x: 0, y: 0, width: 320, height: 234))
        context.setFillColor(red: 1, green: 0, blue: 1, alpha: 1)
        context.fill(CGRect(x: 275, y: 229, width: 1, height: 1))
        guard let edited = context.makeImage() else { throw ScopeFailure("Could not edit the menu fixture") }
        CGImageDestinationAddImage(destination, edited, nil)
        try require(CGImageDestinationFinalize(destination), "Could not encode the menu fixture")
        let changed = try DisplayCapture(reply: png as Data)
        try require(changed.menuPixels != nil && !ScopeMenuLayout.sameLabels(image.menuPixels, changed.menuPixels),
                    "Second menu fixture lacks a distinct header")
        return changed
    }

    static func main() async {
        do {
            try checkDevices()
            try checkBench()
            try checkMenuLabels()
            let images = URL(fileURLWithPath: CommandLine.arguments[1]).deletingLastPathComponent()
            try SweepChecks.run(images.appendingPathComponent("2026-12-23-sweep"))
            let image = try DisplayCapture(reply: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
            try await checkRuns(image: image)
            let changed = try changedMenu(image)
            for scenario in TestScope.Scenario.allCases {
                try await check(scenario, image: image, changed: changed)
            }
            try await checkPanel(image)
        } catch {
            print("FAIL \(error.localizedDescription)")
            exit(1)
        }
    }
}
