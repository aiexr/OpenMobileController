import Foundation
import CoreGraphics

/// Shared geometry for drawing and input: the top half of a disk and a
/// concentric rim, each split along the vertical center line.
struct TaikoGeometry {
    static let keys = ["KeyD", "KeyF", "KeyJ", "KeyK"]
    let center: CGPoint
    let radius: CGFloat
    var innerRadius: CGFloat { radius * 0.67 }

    init(bounds: CGRect) {
        center = CGPoint(x: bounds.midX, y: bounds.maxY - 2)
        radius = max(0, min(bounds.width / 2 - 2, bounds.height - 4))
    }

    static func isRim(_ lane: Int) -> Bool { lane == 0 || lane == 3 }
    static func isLeft(_ lane: Int) -> Bool { lane < 2 }

    func lane(at point: CGPoint) -> Int? {
        let dx = point.x - center.x
        let dy = point.y - center.y
        let distanceSquared = dx * dx + dy * dy
        guard radius > 0, dy <= 0, distanceSquared <= radius * radius else { return nil }
        let left = dx < 0
        if distanceSquared >= innerRadius * innerRadius {
            return left ? 0 : 3
        }
        return left ? 1 : 2
    }
}
