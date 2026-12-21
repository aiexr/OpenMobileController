import Foundation

@main
enum PreviewModeWire {
    static func main() throws {
        let layouts = ControllerLayout.groups.flatMap(\.layouts)
        precondition(layouts.count == Set(layouts.map(\.name)).count)
        precondition(Set(layouts.compactMap(\.rhythmLayout)) == Set(RhythmLayout.allCases))
        let slideKeys = ["4K": "mania4k", "7K": "mania7k", "Taiko": "taiko", "IIDX": "iidx", "SDVX": "sdvx"]
        let modes: [String: PointerMode] = [
            "Trackpad": .trackpad, "Tablet": .tablet, "Gamepad": .gamepad, "MIDI": .midi, "Orbit": .orbit
        ]
        let alternate: [String: PointerMode] = ["IIDX": .gamepad, "SDVX": .gamepad, "Air Bar": .slider]
        precondition(Set(layouts.map(\.name)) == Set(modes.keys).union(RhythmLayout.allCases.map(\.rawValue)))
        for layout in layouts {
            let normal = modes[layout.name] ?? .keyboard
            precondition(layout.mode(controller: false) == normal)
            precondition(layout.mode(controller: true) == (alternate[layout.name] ?? normal))
            precondition(layout.slidePreferenceKey == slideKeys[layout.name].map { "slideAcrossPads." + $0 })
        }

        let code = "012345"
        let auto = Data("OCA \(code)\n".utf8)
        let keyboard = "D KeyD\nP\n"
        let trackpad = PointerFrame.move(9000, -9000).wire + PointerFrame.scroll(2, -4).wire
        let tablet = PointerFrame.absolute(-21, 12000).wire
        var orbit = OrbitTouches<Int>()
        let circle = OrbitTouches<Int>.viewport(in: CGRect(x: 0, y: 0, width: 400, height: 200))
        precondition(circle == CGRect(x: 100, y: 0, width: 200, height: 200))
        precondition(!orbit.begin(9, at: circle.origin, in: circle))
        precondition(orbit.begin(1, at: CGPoint(x: 100, y: 100), in: circle))
        precondition(orbit.begin(2, at: CGPoint(x: 200, y: 100), in: circle))
        var touches = orbit.wire(in: circle)
        precondition(touches == "T 0 0 5000\nT 1 5000 5000\nF\n")
        orbit.move(2, to: CGPoint(x: 501, y: 100), in: circle)
        orbit.end(1)
        precondition(orbit.wire(in: circle) == "T 1 9999 5000\nF\n")
        touches += orbit.wire(in: circle) + "P\n"
        orbit.end(2)
        touches += orbit.wire(in: circle)
        precondition(orbit.wire(in: circle) == "F\n")
        let gamepad = GamepadFrame.button(.a, true).wire
            + GamepadFrame.stick(.right, SIMD2(-40000, 4)).wire + "R\n"
        let midi = MIDIInstrument.piano.wire(note: 60, down: true) + "R\n"
            + MIDIInstrument.drums.wire(note: 36, down: true) + MIDIInstrument.drums.wire(note: 36, down: false)
        let cases: [(String, PointerMode, String)] = [
            ("keyboard", .keyboard, keyboard),
            ("trackpad", .trackpad, trackpad),
            ("tablet", .tablet, tablet),
            ("orbit", .orbit, touches),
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
