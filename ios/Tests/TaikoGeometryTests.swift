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
        let artboard = CGRect(x: 0, y: 0, width: 700, height: 300)
        for count in [4, 7] {
            let lanes = PadGeometry(bounds: artboard, keyCount: count, taiko: false)
            let start = CGPoint(x: 1, y: 150)
            let end = CGPoint(x: 699, y: 150)
            precondition(padSlideTransitions(enabled: false, geometry: lanes, from: start, to: end).isEmpty)
            precondition(lanes.crossedLanes(from: start, to: end) == (0..<count).map(Optional.some))
            precondition(lanes.crossedLanes(from: end, to: start) == (0..<count).reversed().map(Optional.some))
        }

        let taiko = PadGeometry(bounds: artboard, keyCount: 4, taiko: true)
        let drum = TaikoGeometry(bounds: artboard)
        let lineY = drum.center.y - drum.radius * 0.3
        precondition(taiko.crossedLanes(from: CGPoint(x: 0, y: lineY), to: CGPoint(x: 700, y: lineY)) ==
                     [nil, 0, 1, 2, 3, nil])
        let tangentY = drum.center.y - drum.radius
        precondition(taiko.crossedLanes(from: CGPoint(x: 0, y: tangentY), to: CGPoint(x: 700, y: tangentY)) == [nil])

        var owners = PadOwnership<String>()
        precondition(owners.assign("anchor", to: 1) == [.down(1)])
        precondition(owners.assign("slide", to: 0) == [.down(0)])
        precondition(owners.assign("slide", to: 1) == [.up(0)])
        precondition(owners.assign("slide", to: 2) == [.down(2)])
        precondition(owners.assign("slide", to: nil) == [.up(2)])
        precondition(owners.isHeld(1))
        precondition(owners.assign("anchor", to: nil) == [.up(1)])
        precondition(owners.assign("anchor", to: 1) == [.down(1)])
        owners.clear()
        precondition(!owners.isHeld(1))
        precondition(owners.assign("anchor", to: nil).isEmpty)
        print("Pad geometry, sliding and ownership tests passed.")
    }
}
