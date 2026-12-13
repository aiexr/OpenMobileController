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
        print("Pointer protocol, trackpad and tablet geometry tests passed.")
    }
}
