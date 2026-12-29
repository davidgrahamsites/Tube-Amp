import Foundation

enum RangeControl {
    static let microseconds = [25,50,100,250,500,1000,2500,5000,10000,25000,50000]
    static func target(_ hz: Double) -> Int {
        microseconds.min { abs(log(Double($0)*hz/400000)) < abs(log(Double($1)*hz/400000)) }!
    }
    static func timebase(_ trace: WaveTrace, channel: UInt8 = 1, millivolts: Int = 50) throws -> Int {
        let scale = trace.scale
        let label = millivolts == 2000 ? "2 V/div" : "\(millivolts) mV/div"
        guard scale.vertical == label, scale.channel == channel else { throw ScopeFailure("Check the CH\(channel) scale. " + scale.vertical) }
        let text = scale.horizontal
        if text == "2.5 ms/div" { return 2500 }
        guard let ms = microseconds.first(where: {
            text == "\($0) µs/div" || ($0 % 1000 == 0 && text == "\($0/1000) ms/div")
        }) else { throw ScopeFailure("Check the timebase. " + text) }
        return ms
    }

    static func set(_ s: ScopeSession, us: Int, log: Record? = nil, channel: UInt8 = 1, millivolts: Int = 50) async throws {
        var now = try timebase(await s.trace(channel: channel), channel: channel, millivolts: millivolts)
        for _ in microseconds where now != us {
            let old = now
            for attempt in 0..<3 where now == old {
                try Task.checkCancellation()
                if attempt > 0 {
                    // A display read invalidates the cached status. Check again before
                    // making any further turn, and only if the scale is still unchanged.
                    _ = try await s.capture()
                    now = try timebase(await s.trace(channel: channel), channel: channel, millivolts: millivolts)
                    if now != old { break }
                    log?.note("Timebase confirmed unchanged at \(old) us/div. Requesting one detent toward \(us).")
                }
                try await s.press(now < us ? .timeLeft : .timeRight)
                for delay in [510, 940, 1150] {
                    try await Task.sleep(for: .milliseconds(delay))
                    now = try timebase(await s.trace(channel: channel), channel: channel, millivolts: millivolts)
                    if now != old { break }
                }
            }
            guard (old < us && now > old && now <= us) || (old > us && now < old && now >= us)
            else { throw ScopeFailure("Timebase did not advance. \(old) to \(now) µs/div.") }
        }
        guard now == us else { throw ScopeFailure("Check timebase.") }
    }
}
