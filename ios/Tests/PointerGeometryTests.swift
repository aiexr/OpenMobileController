import Foundation
import CoreGraphics

@main
enum PointerGeometryTests {
    static func main() {
        precondition(PointerMode.keyboard.greeting(code: "001234") == "OC1 001234\n")
        precondition(PointerMode.trackpad.greeting(code: "001234") == "OC2 001234\n")
        precondition(PointerMode.tablet.greeting(code: "001234") == "OC2 001234\n")
        precondition(PointerMode.gamepad.greeting(code: "001234") == "OCG 001234\n")
        for (mode, label): (PointerMode, String) in [(.keyboard, "keyboard"), (.trackpad, "trackpad"), (.tablet, "tablet"), (.gamepad, "gamepad")] {
            let request = Data("OCA 001234\n".utf8)
            for count in 0..<request.count {
                precondition(mode.pairing(Data(request.prefix(count)), code: "001234") == .waiting)
            }
            precondition(mode.pairing(request, code: "001234") == .accepted("OK \(label)\n"))
            precondition(mode.pairing(Data("OCA 001235\n".utf8), code: "001234") == .rejected)
            precondition(mode.pairing(request + Data("P\n".utf8), code: "001234") == .rejected)
            precondition(mode.pairing(Data(mode.greeting(code: "001234").utf8), code: "001234") == .accepted("OK\n"))
        }

        precondition(GamepadFrame.button(.left, true).wire == "B LEFT 1\n")
        precondition(GamepadFrame.button(.a, false).wire == "B A 0\n")
        precondition(GamepadFrame.stick(.right, SIMD2(-40000, 40000)).wire == "J R -32767 32767\n")
        let anchor = CGPoint(x: 20, y: 50)
        let left = GamepadFrame.axes(from: anchor, to: CGPoint(x: 10, y: 55), radius: 20)
        precondition(GamepadFrame.stick(.left, left).wire == "J L -16384 8192\n")
        let right = GamepadFrame.axes(from: anchor, to: CGPoint(x: 40, y: 30), radius: 20)
        precondition(GamepadFrame.stick(.right, right).wire == "J R 23170 -23170\n")
        precondition(GamepadFrame.axes(from: anchor, to: anchor, radius: 20) == .zero)
        precondition(GamepadFrame.axes(from: .zero, to: anchor, radius: 0) == .zero)
        precondition(PointerFrame.move(12000, -12000).wire == "M 2048 -2048\n")
        precondition(PointerFrame.scroll(-500, 500).wire == "S -120 120\n")
        precondition(PointerFrame.absolute(-50, 99999).wire == "A 0 9999\n")

        let bounds = CGRect(x: 10, y: 20, width: 100, height: 200)
        precondition(PointerFrame.tabletPosition(CGPoint(x: 60, y: 120), in: bounds) == .absolute(5000, 5000))
        precondition(PointerFrame.tabletPosition(CGPoint(x: -500, y: 500), in: bounds) == .absolute(0, 9999))
        precondition(PointerFrame.tabletPosition(CGPoint(x: Double.nan, y: 20), in: bounds) == nil)
        precondition(PointerFrame.tabletPosition(.zero, in: .zero) == nil)

        var trackpad = TrackpadMotion<Int>()
        precondition(trackpad.update([1: .zero]) == nil)
        precondition(trackpad.update([1: CGPoint(x: 10, y: 20)]) == .move(13, 27))
        // Adding/lifting/replacing a finger starts with a new baseline, not a jump.
        precondition(trackpad.update([1: CGPoint(x: 10, y: 20), 2: CGPoint(x: 700, y: 400)]) == nil)
        precondition(trackpad.update([1: CGPoint(x: 10, y: 38), 2: CGPoint(x: 700, y: 418)]) == .scroll(0, -1))
        precondition(trackpad.update([2: CGPoint(x: 700, y: 418)]) == nil)
        precondition(trackpad.update([3: CGPoint(x: 25, y: 10)]) == nil)
        precondition(trackpad.update([3: CGPoint(x: 25, y: 11)]) == .move(0, 1))
        precondition(trackpad.update([3: .zero, 4: .zero, 5: .zero]) == nil)
        precondition(trackpad.update([3: CGPoint(x: 100, y: 100)]) == nil)
        trackpad.reset()
        precondition(trackpad.update([3: CGPoint(x: 800, y: 800)]) == nil)

        var tap = TrackpadTap<Int>()
        func point(_ x: CGFloat, _ y: CGFloat = 0) -> CGPoint { CGPoint(x: x, y: y) }
        tap.begin(1, at: .zero, time: 1, blocked: false)
        precondition(tap.end(1, at: point(2), time: 1.08, blocked: false) == .primary)
        tap.begin(1, at: .zero, time: 2, blocked: false)
        tap.begin(2, at: point(30), time: 2.04, blocked: false)
        precondition(tap.end(1, at: .zero, time: 2.1, blocked: false) == nil)
        precondition(tap.end(2, at: point(30), time: 2.11, blocked: false) == .secondary)
        tap.begin(1, at: .zero, time: 3, blocked: false)
        tap.begin(2, at: point(30), time: 3.05, blocked: false)
        tap.move(2, to: point(30, 24), blocked: false)
        precondition(!tap.couldClick)
        precondition(tap.end(1, at: .zero, time: 3.1, blocked: false) == nil)
        precondition(tap.end(2, at: point(30), time: 3.12, blocked: false) == nil)
        tap.begin(1, at: .zero, time: 4, blocked: false)
        precondition(tap.end(1, at: .zero, time: 4.5, blocked: false) == nil)
        tap.begin(1, at: .zero, time: 5, blocked: true)
        precondition(tap.end(1, at: .zero, time: 5.1, blocked: false) == nil)
        tap.begin(1, at: .zero, time: 6, blocked: false)
        tap.reset()
        precondition(tap.end(1, at: .zero, time: 6.1, blocked: false) == nil)

        precondition(TabletArea().frame(in: bounds) == bounds)
        let inset = TabletArea(width: 0.5, height: 0.25, horizontal: 1, vertical: 0.5).frame(in: bounds)
        precondition(inset == CGRect(x: 60, y: 95, width: 50, height: 50))
        precondition(PointerFrame.tabletPosition(point(85, 120), in: inset) == .absolute(5000, 5000))
        precondition(PointerFrame.tabletPosition(point(200, 60), in: inset) == .absolute(9999, 0))
        let clamped = TabletArea(width: 0, height: 2, horizontal: -1, vertical: 3).frame(in: bounds)
        precondition(clamped == CGRect(x: 10, y: 20, width: 15, height: 200))

        for mode: PointerMode in [.keyboard, .trackpad, .gamepad] {
            precondition(!PencilHover.enabled(mode: mode, connected: true, optedIn: true, available: true))
        }
        precondition(!PencilHover.enabled(mode: .tablet, connected: true, optedIn: false, available: true))
        precondition(!PencilHover.enabled(mode: .tablet, connected: false, optedIn: true, available: true))
        precondition(!PencilHover.enabled(mode: .tablet, connected: true, optedIn: true, available: false))
        precondition(PencilHover.enabled(mode: .tablet, connected: true, optedIn: true, available: true))

        // Hover tracks only the active region. A contact still clamps at the edges when dragging out.
        precondition(PencilHover.position(point(200, 60), in: inset, touching: false) == nil)
        precondition(PencilHover.position(point(85, 120), in: inset, touching: true) == nil)
        precondition(PencilHover.position(point(85, 120), in: inset, touching: false)?.wire == "A 5000 5000\n")
        for size in [CGSize(width: 1366, height: 1024), CGSize(width: 1024, height: 768),
                     CGSize(width: 744, height: 1133), CGSize(width: 500, height: 700)] {
            let area = TabletArea(width: 0.7, height: 0.5, horizontal: 0.3, vertical: 1)
                .frame(in: CGRect(origin: .zero, size: size))
            for p in [area.origin, point(area.midX, area.midY), point(area.maxX - 1, area.maxY - 1)] {
                precondition(PencilHover.position(p, in: area, touching: false) == PointerFrame.tabletPosition(p, in: area))
            }
        }
        var hover = PencilHover()
        hover.update(.absolute(0, 0))
        precondition(hover.takeIfReady(pendingSends: 0) == .absolute(0, 0))
        for x in 1...9999 {
            hover.update(.absolute(x, 5000))
            precondition(hover.takeIfReady(pendingSends: 1) == nil)
        }
        precondition(hover.takeIfReady(pendingSends: 0)?.wire == "A 9999 5000\n")
        precondition(hover.takeIfReady(pendingSends: 0) == nil)
        hover.update(.absolute(9999, 5000))
        precondition(hover.takeIfReady(pendingSends: 0) == nil)
        // Exit or contact supersedes an unsent position. Re-entry can send the same point again.
        hover.update(.absolute(50, 70))
        hover.update(nil)
        precondition(hover.takeIfReady(pendingSends: 0) == nil)
        hover.update(.absolute(9999, 5000))
        precondition(hover.takeIfReady(pendingSends: 0) == .absolute(9999, 5000))
        hover.update(.move(3, 4))
        precondition(hover.takeIfReady(pendingSends: 0) == nil)

        var gyro = GyroCursorMotion()
        let gravity = SIMD3<Double>(0, 0, -1)
        let sample = SIMD3<Double>(0, 1, 1)
        precondition(gyro.update(time: 0, rotation: sample, gravity: gravity, screenRight: 1, sensitivity: 1) == nil)
        precondition(gyro.update(time: 1.0 / 60, rotation: sample, gravity: gravity, screenRight: 1, sensitivity: 1) == .move(9, 9))
        precondition(gyro.update(time: 2.0 / 60, rotation: sample, gravity: gravity, screenRight: -1, sensitivity: 1) == nil)
        precondition(gyro.update(time: 3.0 / 60, rotation: sample, gravity: gravity, screenRight: -1, sensitivity: 1) == .move(9, -9))
        precondition(gyro.update(time: 1, rotation: sample, gravity: gravity, screenRight: -1, sensitivity: 1) == nil)
        precondition(gyro.update(time: 1.02, rotation: .zero, gravity: gravity, screenRight: -1, sensitivity: 1) == nil)
        let large = SIMD3<Double>(0, 1_000, 1_000)
        precondition(gyro.update(time: 1.06, rotation: large, gravity: gravity, screenRight: -1, sensitivity: 2) == .move(160, -160))
        precondition(gyro.update(time: 1.08, rotation: sample, gravity: .zero, screenRight: -1, sensitivity: 1) == nil)
        print("Pointer and gamepad protocol and geometry tests passed.")
    }
}
