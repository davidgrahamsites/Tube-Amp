import Foundation

private final class TestPort: InstrumentPort {
    var replies: [String: String]
    var sent: [String] = []
    var requests: [String] = []
    init(_ replies: [String:String]) { self.replies = replies }
    func query(_ command: String) throws -> String {
        requests.append(command)
        guard command.hasSuffix("?"), let response = replies[command] else {
            throw ScopeFailure("Unexpected query \(command)")
        }
        return response
    }
    func send(_ command: String) throws { sent.append(command) }
}

extension LiveFeedChecks {
    static func checkDevices() throws {
        func reject(_ work: () throws -> Void) throws {
            do { try work() } catch { return }
            throw ScopeFailure("An invalid request was accepted")
        }
        let g = TestPort(["*IDN?": "RIGOL TECHNOLOGIES,DG1022Z,fixture,1"])
        try reject { _ = try Rigol(g) }
        try require(g.requests == ["*IDN?"] && g.sent.isEmpty, "Wrong generator touched")
        g.replies["*IDN?"] = "RIGOL TECHNOLOGIES,DG1022,fixture,1"
        for ch in BenchChannel.allCases {
            for (command, reply) in ["OUTP:LOAD":"Infinity", "VOLT:UNIT":"VPP", "OUTP":"OFF",
                "FUNC":ch.label + ":SIN", "FREQ":ch.label + ":1.000000e+03", "VOLT":ch.label + ": 2.0e-01", "VOLT:OFFS":"0"] {
                g.replies[command + ch.suffix + "?"] = reply
            }
        }
        let generator = try Rigol(g)
        let samples = try generator.read()
        try require(samples.count == 2 && samples[1].amplitude == 0.2 && g.sent.isEmpty, "Generator read changed output")
        let tone = ToneSettings(wave: .sine, hz: 1000, vpp: 0.2, highZ: true)
        g.replies["OUTP:CH2?"] = "ON"
        try reject { try generator.apply(tone, to: .two) }
        g.replies["OUTP:CH2?"] = "OFF"
        try reject { try generator.apply(ToneSettings(wave: .sine, hz: .nan, vpp: 0.2, highZ: true), to: .one) }
        try require(g.sent.isEmpty, "Generator wrote before checking range or output")
        try generator.apply(tone, to: .two)
        try require(g.sent == ["FUNC:CH2 SIN","OUTP:LOAD:CH2 INF","VOLT:UNIT:CH2 VPP","VOLT:OFFS:CH2 0",
                               "FREQ:CH2 1000.0","VOLT:CH2 0.2"], "Unexpected DG1022 command sequence")
        g.replies["FREQ:CH2?"] = "CH1:1000"
        try reject { _ = try generator.read() }
        g.replies["VOLT?"] = "0.7"
        try reject { try generator.apply(tone, to: .one) }
        try require(g.sent.count == 12, "Generator retried a mismatched write")
        try generator.off(.one)
        try require(g.sent.last == "OUTP OFF", "Wrong generator off command")

        let p = TestPort(["*IDN?":"GW INSTEK,GPD-3303D,fixture,V2.11","STATUS?":"00010010"])
        try reject { _ = try Instek(p) }
        p.replies["*IDN?"] = "GW INSTEK,GPD-3303S,fixture, V2.11"
        for id in 1...2 {
            p.replies["VSET\(id)?"] = "1.250V"
            p.replies["ISET\(id)?"] = "0.050A"
            p.replies["VOUT\(id)?"] = "0.000V"
            p.replies["IOUT\(id)?"] = "0.000A"
        }
        let supply = try Instek(p)
        let sample = try supply.read()
        try require(sample.output == "Off" && sample.tracking == "Independent" && sample.rails[1].measuredV == 0 &&
                    sample.rails[1].setV == 1.25 && p.sent.isEmpty, "Wrong Instek readback")
        let rail = RailSettings(volts: 1.25, amps: 0.05)
        for status in ["00010110","00110010","00100010","00010000","00010?10",""] {
            p.replies["STATUS?"] = status
            try reject { try supply.apply(rail, to: .one) }
        }
        p.replies["STATUS?"] = "00010010"
        p.replies["*IDN?"] = "GW INSTEK,GPD-3303S,fixture,V1.01"
        try reject { try Instek(p).apply(rail, to: .one) }
        try reject { try supply.apply(RailSettings(volts: 32, amps: 3.2), to: .two) }
        try reject { try supply.apply(RailSettings(volts: 1, amps: 0.0001), to: .two) }
        try require(p.sent.isEmpty, "Invalid supply request reached port")
        try supply.apply(rail, to: .two)
        try require(p.sent == ["OUT0","ISET2:0.050","VSET2:1.250"], "Wrong supply order or channel")
        p.replies["ISET1?"] = "0.510A"
        try reject { try supply.apply(rail, to: .one) }
        try require(p.sent.count == 6, "Supply retried a mismatched write")
        print("PASS instrument fixtures · exact models, both channels, status bits, readback, guards and output off")
        for args in [["read","scope","--count","0"],["read","scope","--count","1001"],["read","all"],
                     ["read","screen"],["read","rigol","--send","OUTP ON"],["read","scope","--channel","3"],
                     ["read","scope","--interval-ms","5"],["write","instek"]] {
            try reject { _ = try BenchRequest(args) }
        }
        let valid = try BenchRequest(["read","all","--port","/dev/cu.usb-X","--count","3"])
        try require(valid.count == 3 && valid.kind == .all, "Rejected valid read loop")
        print("PASS local command · bounded loops, explicit port, invalid channels and write rejection")
    }
}
