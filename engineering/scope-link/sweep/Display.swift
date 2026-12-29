import Foundation

enum RigolDisplay {
    static func release(_ port: RigolPort) throws {
        try port.send("SYST:LOC")
        print("Sent local control. USB polling stopped.")
    }

    static func enable() throws {
        let p = try RigolPort()
        let g = try Rigol(p)
        defer { try? release(p) }
        let state = try g.read()
        print("Rigol output states", state.map(\.outputOn))
        // DISP? timed out on this unit. Report the actual command status only.
        let first = try p.query("SYST:ERR?")
        guard first.hasPrefix("+0,") || first.hasPrefix("0,") else { throw ScopeFailure(first) }
        try p.send("DISPLAY ON")
        print("Sent DISPLAY ON. The LCD itself needs a visual check.")
        let result = try p.query("SYST:ERR?")
        print("SYST:ERR?", result)
        guard result.hasPrefix("+0,") || result.hasPrefix("0,") else { throw ScopeFailure(result) }
    }
}
