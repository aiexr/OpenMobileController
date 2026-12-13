import Foundation
import CoreGraphics

@main
enum PointerGeometryTests {
    static func main() {
        precondition(PointerMode.keyboard.greeting(code: "001234") == "OC1 001234\n")
        precondition(PointerMode.trackpad.greeting(code: "001234") == "OC2 001234\n")
        precondition(PointerMode.tablet.greeting(code: "001234") == "OC2 001234\n")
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
        print("Pointer protocol, trackpad tap/scroll and configurable tablet geometry tests passed.")
    }
}
