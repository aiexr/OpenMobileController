import Foundation
import CoreGraphics

@main
enum TaikoGeometryTests {
    static func main() {
        for size in [CGSize(width: 700, height: 240), CGSize(width: 300, height: 650), CGSize(width: 980, height: 680)] {
            let bounds = CGRect(origin: CGPoint(x: 7, y: 11), size: size)
            let drum = TaikoGeometry(bounds: bounds)
            let r = drum.radius
            let center = drum.center
            func lane(_ x: CGFloat, _ y: CGFloat) -> Int? {
                drum.lane(at: CGPoint(x: center.x + x * r, y: center.y + y * r))
            }

            precondition(drum.radius > 0)
            precondition(bounds.contains(CGPoint(x: center.x - r, y: center.y)))
            precondition(bounds.contains(CGPoint(x: center.x + r, y: center.y)))
            precondition(bounds.contains(CGPoint(x: center.x, y: center.y - r)))
            precondition(lane(-0.60, -0.60) == 0)
            precondition(lane(-0.25, -0.25) == 1)
            precondition(lane(0.25, -0.25) == 2)
            precondition(lane(0.60, -0.60) == 3)
            precondition(lane(0, 0) == 2)
            precondition(lane(0, -0.66) == 2)
            precondition(lane(0, -0.68) == 3)
            precondition(lane(0.91, -0.91) == nil)
            precondition(lane(0, -1.01) == nil)
            precondition(lane(-0.30, 0.02) == nil)
        }
        precondition(TaikoGeometry(bounds: .zero).lane(at: .zero) == nil)
        precondition(TaikoGeometry.keys == ["KeyD", "KeyF", "KeyJ", "KeyK"])
        print("Taiko geometry tests passed.")
    }
}
