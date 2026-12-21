import Foundation

@main
enum PreviewModeWire {
    static func main() throws {
        let code = "012345"
        let auto = Data("OCA \(code)\n".utf8)
        let keyboard = "D KeyD\nP\n"
        let trackpad = PointerFrame.move(9000, -9000).wire + PointerFrame.scroll(2, -4).wire
        let tablet = PointerFrame.absolute(-21, 12000).wire
        let gamepad = GamepadFrame.button(.a, true).wire
            + GamepadFrame.stick(.right, SIMD2(-40000, 4)).wire + "R\n"
        let midi = MIDIInstrument.piano.wire(note: 60, down: true) + "R\n"
            + MIDIInstrument.drums.wire(note: 36, down: true) + MIDIInstrument.drums.wire(note: 36, down: false)
        let cases: [(String, PointerMode, String)] = [
            ("keyboard", .keyboard, keyboard),
            ("trackpad", .trackpad, trackpad),
            ("tablet", .tablet, tablet),
            ("gamepad", .gamepad, gamepad),
            ("midi", .midi, midi),
            ("slider", .slider, SliderState(cells: 0x80000001, beams: 7).wire),
        ]
        var streams: [[String: String]] = []
        for (name, mode, frames) in cases {
            guard case .accepted(let detected) = mode.pairing(auto, code: code) else {
                fatalError("The phone rejected Follow iPhone in \(name)")
            }
            // Use the same phone pairing implementation as the app, including
            // delayed reply until an exact code/frame arrives.
            for n in 0..<auto.count {
                precondition(mode.pairing(Data(auto.prefix(n)), code: code) == .waiting)
            }
            precondition(mode.pairing(Data("OCA 012346\n".utf8), code: code) == .rejected)
            precondition(mode.pairing(auto + Data("P\n".utf8), code: code) == .rejected)
            streams.append(["mode": "auto", "detected": name, "hello": String(decoding: auto, as: UTF8.self),
                            "frames": detected + frames])

            let legacy = mode.greeting(code: code)
            guard case .accepted(let reply) = mode.pairing(Data(legacy.utf8), code: code) else {
                fatalError("The phone rejected explicit pairing in \(name)")
            }
            streams.append(["mode": name, "hello": legacy, "frames": reply + frames])
            if mode == .keyboard {
                // Keep supporting desktop MIDI conversion of older keyboard layouts.
                streams.append(["mode": "legacy_midi", "hello": legacy, "frames": reply + keyboard])
            }
        }
        FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: streams))
    }
}
