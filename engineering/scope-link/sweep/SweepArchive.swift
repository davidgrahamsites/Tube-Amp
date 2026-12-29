import Foundation

enum SweepArchive {
    static let parent = URL.documentsDirectory.appendingPathComponent("Scope Link Runs")
    static func makeFolder(number: Int) throws -> URL {
        try FileManager.default.createDirectory(at: parent, withIntermediateDirectories: true)
        let time = Date.now.ISO8601Format().replacingOccurrences(of: ":", with: "-")
        let dir = parent.appendingPathComponent("\(time)-Audio-Sweep-\(number)-\(UUID().uuidString.prefix(5))")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false)
        let settings = "Direct CH1 audio sweep \(number) · \(time) UTC\nDG1022 CH1 to SDS1062CM CH1 · BNC · 200 mVpp sine · High Z · 0 V offset · DC · 1× · 50 mV/div\n"
        try settings.write(to: dir.appendingPathComponent("run.txt"), atomically: true, encoding: .utf8)
        return dir
    }
    static func history() -> [URL] {
        let urls = (try? FileManager.default.contentsOfDirectory(at: parent, includingPropertiesForKeys: nil)) ?? []
        return urls.filter { $0.lastPathComponent.contains("-Audio-Sweep") }
            .sorted { $0.lastPathComponent > $1.lastPathComponent }
            .filter { FileManager.default.fileExists(atPath: $0.appendingPathComponent("sweep.csv").path) }
    }
    static func export(_ dir: URL) throws -> [SweepPoint] {
        let source = dir.appendingPathComponent("readings")
        let log = try String(contentsOf: dir.appendingPathComponent("readings.log"), encoding: .utf8)
        let messages = log.components(separatedBy: .newlines)
        var details = "rigol_Hz,read,utc,scope_Hz,min_mV,max_mV,mVpp,us_per_div,raw_AC_RMS_codes,screen\n"
        var lines = ""
        var points = [SweepPoint]()
        for (i,hz) in SequenceDriver.frequencies.enumerated() {
            let key = String(format: "%02d", i+1)
            let settings = try JSONDecoder().decode([GeneratorReading].self,from: Data(contentsOf:source.appendingPathComponent(key+".json")))
            guard settings.count == 1, let g = settings.first, g.outputOn, g.channel == 1, g.waveform == "SIN",
                  g.loadOhms == "High Z", g.unit == "VPP", g.offsetV == 0, g.amplitude == 0.2,
                  g.frequencyHz == hz, log.contains("Recorded \(key) \(hz) Hz") else {
                throw ScopeFailure("Unverified step \(key) at \(hz) Hz.")
            }
            let point = try SweepPoint.load(source, index: i)
            points.append(point)
            lines += "\(hz)"
            for (n,v) in point.reads.enumerated() {
                let label = "\(key)-\(n+1)"
                let us = RangeControl.target(hz)
                guard let line = messages.first(where: { $0.hasSuffix(" \(label).png") }),
                      let time = line.split(separator: " ").first, log.contains(" \(label) \(us) us/div,") else {
                    throw ScopeFailure("Missing timestamp or timebase at \(label).")
                }
                details += "\(hz),\(n+1),\(time),\(v.hz),\(v.minMV),\(v.maxMV),\(v.peak),\(us),\(v.rms),readings/\(label).png\n"
                lines += " \(v.minMV) \(v.maxMV) \(v.hz)"
            }
            lines += "\n"
        }
        let after = try JSONDecoder().decode([GeneratorReading].self,from: Data(contentsOf:source.appendingPathComponent("after.json")))
        guard after.map(\.channel) == [1,2], after.allSatisfy({!$0.outputOn}), log.contains("Rigol CH1 OFF verified.") else {
            throw ScopeFailure("Check the generator. Missing shutdown confirmation.")
        }
        // Publish the history entry only after validating all evidence and shutdown.
        let summary = try SweepSummary.csv(points)
        for (name, text) in [("lcd.txt",lines),("captures.csv",details),("sweep.csv",summary)] {
            try text.write(to: dir.appendingPathComponent(name), atomically: true, encoding: .utf8)
        }
        return points
    }
}
