import Observation
import Foundation

enum GeneratorWave: String, CaseIterable, Identifiable {
    case sine = "Sine"
    case square = "Square"
    case triangle = "Triangle"
    case sawtooth = "Sawtooth"
    case pulse = "Pulse"
    case noise = "White noise"
    case sweep = "Log sweep"

    var id: Self { self }

    var keyLegend: String {
        switch self {
        case .sine: "SINE"
        case .square: "SQR"
        case .triangle: "TRI"
        case .sawtooth: "SAW"
        case .pulse: "PULSE"
        case .noise: "NOISE"
        case .sweep: "SWEEP"
        }
    }

    var native: ScopeWaveform {
        switch self {
        case .sine: ScopeWaveSine
        case .square: ScopeWaveSquare
        case .triangle: ScopeWaveTriangle
        case .sawtooth: ScopeWaveSawtooth
        case .pulse: ScopeWavePulse
        case .noise: ScopeWaveNoise
        case .sweep: ScopeWaveSweep
        }
    }
}

private final class HeadphoneTone {
    let handle: OpaquePointer

    init(_ handle: OpaquePointer) {
        self.handle = handle
    }

    deinit { scope_tone_close(handle) }
}

@MainActor
@Observable
final class GeneratorState {
    var waveform = GeneratorWave.sine
    var frequency = 1_000.0
    var endFrequency = 20_000.0
    var sweepSeconds = 5.0
    var duty = 50.0
    var level = -60.0
    private(set) var stopping = false
    private(set) var note = "Built-in headphone jack · left channel."
    private var output: HeadphoneTone?

    var running: Bool { output != nil }

    func start() {
        guard !running, !stopping else { return }
        let settings = ScopeToneSettings(
            waveform: waveform.native,
            frequency: waveform == .noise ? 1_000 : frequency,
            end_frequency: endFrequency,
            sweep_seconds: sweepSeconds,
            duty: waveform == .pulse ? duty / 100 : 0.5
        )
        var message = [CChar](repeating: 0, count: 384)
        guard let handle = scope_tone_open(settings, &message, message.count) else {
            note = String(decoding: message.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self)
            return
        }
        output = HeadphoneTone(handle)
        scope_tone_level(handle, level)
        note = "Output on · headphone left."
    }

    func updateLevel() {
        guard let output, !stopping else { return }
        scope_tone_level(output.handle, level)
    }

    func watchRoute() async {
        while !Task.isCancelled && running {
            if output.map({ scope_tone_route_valid($0.handle) }) != true {
                abort("Headphone route lost. Output stopped.")
                return
            }
            try? await Task.sleep(for: .milliseconds(200))
        }
    }

    func stop() async {
        guard let output, !stopping else { return }
        stopping = true
        scope_tone_mute(output.handle)
        try? await Task.sleep(for: .milliseconds(45))
        if self.output === output { abort("Output off.") }
    }

    func abort(_ reason: String = "Output off.") {
        if let output { scope_tone_mute(output.handle) }
        output = nil
        stopping = false
        note = reason
    }
}


