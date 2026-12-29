import Foundation

struct BenchRequest {
    enum Kind: String { case scope, rigol, instek, all, screen }
    let kind: Kind
    var count = 1
    var delay = 500
    var channel: UInt8 = 1
    var port = ""
    var folder: URL?
    static let usage = """
    bench scan
    bench read scope|rigol|instek|all|screen [--count 1..1000] [--interval-ms 100..60000]
      [--channel 1|2] [--port /dev/cu.usb…] [--save NEW_DIRECTORY]
    Select a port for instek or all. Select a new directory for screen.
    """

    init(_ args: [String]) throws {
        guard args.count >= 2, args[0] == "read", let target = Kind(rawValue: args[1]), args.count.isMultiple(of: 2)
        else { throw ScopeFailure(Self.usage) }
        kind = target
        var seen = Set<String>()
        for i in stride(from: 2, to: args.count, by: 2) {
            let key = args[i], value = args[i + 1]
            guard seen.insert(key).inserted, !value.isEmpty else { throw ScopeFailure(Self.usage) }
            switch key {
            case "--count": count = Int(value) ?? 0
            case "--interval-ms": delay = Int(value) ?? 0
            case "--channel" where target == .scope || target == .all: channel = UInt8(value) ?? 0
            case "--port" where target == .instek || target == .all: port = value
            case "--save": folder = URL(fileURLWithPath: value, isDirectory: true)
            default: throw ScopeFailure(Self.usage)
            }
        }
        guard (1...1000).contains(count), (100...60000).contains(delay), [1,2].contains(channel),
              kind != .screen || folder != nil, !(kind == .instek || kind == .all) || !port.isEmpty
        else { throw ScopeFailure(Self.usage) }
    }
}

// Only the explicit run path can program outputs.
enum BenchCommand {
    static func run(_ args: [String]) async -> Int32 {
        if args.first == "run" { return await RunCommand.run(Array(args.dropFirst())) }
        let scope = ScopeSession()
        if args == ["scan"] { print(await scope.scan()); return 0 }
        let rigol = RigolSession { try $0.read() }
        let instek = InstekSession { try $0.read() }
        var stage = "Request"
        do {
            let request = try BenchRequest(args)
            let readScope = [.scope, .all, .screen].contains(request.kind)
            let readRigol = [.rigol, .all].contains(request.kind)
            let readInstek = [.instek, .all].contains(request.kind)
            let log = try BenchLog(request.folder)
            defer { try? log.file?.close() }
            let path = request.port
            if readScope {
                stage = "Siglent"
                _ = try await scope.connect()
            }
            for index in 1...request.count {
                if index > 1 { try await Task.sleep(for: .milliseconds(request.delay)) }
                if readScope {
                    stage = "Siglent"
                    if request.kind == .screen, let directory = request.folder {
                        let shot = try await scope.capture()
                        let name = "screen-\(index).\(shot.fileExtension)"
                        try shot.bytes.write(to: directory.appendingPathComponent(name), options: .withoutOverwriting)
                        try log.append(["file": name], instrument: "Siglent screen", index: index)
                    } else {
                        let trace = try await scope.trace(channel: request.channel)
                        try log.trace(trace, index: index)
                    }
                }
                if readRigol {
                    stage = "Rigol DG1022"
                    let sample = try await index == 1 ? rigol.connect { try Rigol(RigolPort()) } : rigol.perform()
                    try log.append(sample, instrument: stage, index: index)
                }
                if readInstek {
                    stage = "GW Instek GPD-3303S"
                    let sample = try await index == 1 ? instek.connect { try Instek(InstekPort(path: path)) } : instek.perform()
                    try log.append(sample, instrument: stage, index: index)
                }
            }
            await scope.disconnect()
            await rigol.disconnect()
            await instek.disconnect()
            return 0
        } catch {
            await scope.disconnect()
            await rigol.disconnect()
            await instek.disconnect()
            FileHandle.standardError.write(Data("\(stage) · \(error.localizedDescription)\n".utf8))
            return 1
        }
    }
}
