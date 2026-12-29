import Foundation

extension LiveFeedChecks {
    static func checkBench() throws {
        var r = BenchRun()
        try require(r.end == nil && r.gain == nil && !r.ready, "Blank worksheet reported results")
        for value in ["", "0", "-1", "1,000", "NaN", "inf", "1e5", "2.3.4", "1 V"] {
            try require(BenchRun.number(value) == nil, "Invalid voltage \(value)")
        }
        r.sample = "Practice"
        r.identified = true
        r.p1 = "171"
        r.p2 = "171"
        try require(r.end == nil, "Tied windings selected")
        r.p2 = "170"
        try require(r.end == nil, "No error limits supplied")
        r.setLimit("p1", "0.6")
        try require(r.end == nil, "Missing P2 error")
        r.setLimit("p2", "0.5")
        try require(r.end == nil, "Overlapping bands")
        r.setLimit("p2", "0.4")
        try require(r.end == nil, "Touching bands")
        r.setLimit("p2", "0.39")
        try require(r.end == "P2", "P2 selection")
        r.p2 = "174"
        try require(r.end == "P1", "P1 selection")
        r.pair = "50"
        try require(!r.pairInRange, "Missing load uncertainty")
        r.setLimit("load","0.01")
        for (value, expected) in [("49.50",false),("49.51",true),("50.49",true),("50.50",false),("100",false)] {
            r.pair = value
            try require(r.pairInRange == expected, "Load \(value)")
        }
        r.pair = "50"
        r.load = .single
        r.pair = "49.8601"
        try require(r.pairInRange, "Single lower edge")
        r.pair = "49.9399"
        try require(r.pairInRange, "Single upper edge")
        r.pair = "49.9400"
        try require(!r.pairInRange, "Single over limit")
        r.load = .parallel
        r.pair = "50"
        r.cap = "Practice film"
        r.loadChecked = true
        r.instrument = "Offline fixture"
        try require(!r.mayRecord(.before), "Missing source check")
        r.setupChecked = true
        try require(r.mayRecord(.before) && !r.mayRecord(.output), "Before order")
        r.values[BenchStep.before.key] = "100"
        try require(r.mayRecord(.output) && !r.mayRecord(.after), "Output order")
        r.values[BenchStep.output.key] = "1.58"
        r.values[BenchStep.after.key] = "98"
        try require(r.gain == nil, "No sine check")
        r.clean = true
        guard let g = r.gain else { throw ScopeFailure("No gain") }
        try require(abs(g.first - 15.8) < 1e-10 && abs(g.repeatGain - 1580/98.0) < 1e-10, "Gain units")
        try require(g.changeMV == -2 && g.changePercent == -2, "Source drift")
        try require(r.gainBounds == nil && r.report().contains("HOLD"), "Missing AC uncertainty")
        r.setLimit(BenchStep.before.key,"0.5")
        r.setLimit(BenchStep.after.key,"0.5")
        r.setLimit(BenchStep.output.key,"0.01")
        try require(r.levelIssue?.contains("input change") == true && !r.clean, "Drift or stale confirmation")
        r.values[BenchStep.after.key] = "100"
        r.clean = true
        try require(abs((r.gainBounds?.upperBound ?? 0) - 1590/99.5) < 1e-9, "Worst upper bound")
        var legacy = r
        legacy.bounds = nil
        legacy.fittedLoad = nil
        let restored = try JSONDecoder().decode(BenchRun.self, from: JSONEncoder().encode(legacy))
        try require(!restored.ready && restored.end == nil && restored.values == r.values, "Legacy worksheet")
        r.values[BenchStep.after.key] = "98"
        r.method = .meter
        try require(r.report().contains("Meter ratio"), "Meter source")
        r.method = .scopePP
        for (key,value) in r.values {
            r.values[key] = String((Double(value) ?? 0) * 2 * sqrt(2.0))
        }
        try require(abs((r.gain?.changeMV ?? 0) + 2) < 1e-9 && r.report().contains("Approximate scope ratio"),
                    "Peak to peak conversion")
        r.responseNotes["Mixer20000"] = "Simulation for test only"
        let parent = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        let store = BenchStore(file: parent.appending(path: "test.json"))
        defer { try? FileManager.default.removeItem(at: parent) }
        try store.write(r)
        try require(try store.read() == r, "Draft round-trip")
        let stamp = Date(timeIntervalSince1970: 1)
        let folder = try BenchStore.export(r, to: parent, at: stamp)
        let text = try String(contentsOf: folder.appending(path: "Readings.txt"), encoding: .utf8)
        try require(text == r.report(at: stamp), "Saved report differs")
        var rejected = false
        do { _ = try BenchStore.export(r, to: parent, at: stamp) } catch { rejected = true }
        try require(rejected && FileManager.default.fileExists(atPath: folder.path), "Record was overwritten")
        r.clearLevels()
        try require(r.gain == nil && !r.started && !r.ready && r.end == "P1", "Clear AC readings")
        print("PASS bench · winding bands, both loads, setup, units, drift, gain limits, legacy draft and export")
    }

    static func checkFrame(_ feed: LiveFeed, expected: Data) throws {
        guard let frame = BenchCapture.take(from: feed) else { throw ScopeFailure("Missing attachment") }
        var r = BenchRun()
        r.frames[BenchStep.before.key] = frame
        let parent = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        let store = BenchStore(file: parent.appending(path: "draft.json"))
        defer { try? FileManager.default.removeItem(at: parent) }
        try store.write(r)
        let draft = try store.read()
        let directory = try BenchStore.export(draft, to: parent)
        let data = try Data(contentsOf: directory.appending(path: "1-input." + frame.fileExtension))
        try require(data == expected && frame.date == feed.receivedDate && draft.gain == nil, "USB evidence mismatch")
        try require(draft.report().contains(frame.summary), "Evidence metadata lost")
        print("PASS attachment · \(frame.fileExtension) matches USB source")
    }
}
