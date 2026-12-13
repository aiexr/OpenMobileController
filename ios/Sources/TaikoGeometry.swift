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

/// Finds every positive-length region visited along a straight touch segment.
/// A tangent alone does not trigger a pad.
struct PadGeometry {
    let bounds: CGRect
    let keyCount: Int
    let taiko: Bool

    func lane(at point: CGPoint) -> Int? {
        guard keyCount > 0, bounds.width > 0, bounds.height > 0, bounds.contains(point) else { return nil }
        if taiko { return TaikoGeometry(bounds: bounds).lane(at: point) }
        return min(keyCount - 1, Int((point.x - bounds.minX) / bounds.width * CGFloat(keyCount)))
    }

    func crossedLanes(from start: CGPoint, to end: CGPoint) -> [Int?] {
        guard start != end, keyCount > 0, bounds.width > 0, bounds.height > 0 else { return [] }
        let dx = end.x - start.x
        let dy = end.y - start.y
        var cuts: [CGFloat] = [0, 1]
        func line(_ offset: CGFloat, _ direction: CGFloat) {
            guard direction != 0 else { return }
            cuts.append(offset / direction)
        }
        // Horizontal edges are common to both playable canvases.
        line(bounds.minY - start.y, dy)
        line(bounds.maxY - start.y, dy)
        if taiko {
            let drum = TaikoGeometry(bounds: bounds)
            line(drum.center.x - start.x, dx)
            line(drum.center.y - start.y, dy)
            let x = start.x - drum.center.x
            let y = start.y - drum.center.y
            let a = dx * dx + dy * dy
            let b = x * dx + y * dy
            for radius in [drum.radius, drum.innerRadius] {
                let discriminant = b * b - a * (x * x + y * y - radius * radius)
                guard discriminant >= 0 else { continue }
                let root = sqrt(discriminant)
                cuts += [(-b - root) / a, (-b + root) / a]
            }
        } else {
            let width = bounds.width / CGFloat(keyCount)
            for boundary in 0...keyCount {
                line(bounds.minX + CGFloat(boundary) * width - start.x, dx)
            }
        }

        let unique = cuts.filter { $0 >= 0 && $0 <= 1 }.sorted()
        var result: [Int?] = []
        for (first, second) in zip(unique, unique.dropFirst()) where second - first > 1e-10 {
            let t = (first + second) / 2
            let hit = lane(at: CGPoint(x: start.x + dx * t, y: start.y + dy * t))
            if result.isEmpty || result.last! != hit { result.append(hit) }
        }
        return result
    }
}

/// One down for the first owner of a lane; one up for its last owner.
struct PadOwnership<Finger: Hashable> {
    enum Event: Equatable {
        case down(Int)
        case up(Int)
    }

    private var lanes: [Finger: Int] = [:]
    private var counts: [Int: Int] = [:]

    func isHeld(_ lane: Int) -> Bool { counts[lane, default: 0] > 0 }

    mutating func assign(_ finger: Finger, to lane: Int?) -> [Event] {
        guard lanes[finger] != lane else { return [] }
        var events: [Event] = []
        if let previous = lanes.removeValue(forKey: finger) {
            let count = counts[previous, default: 1] - 1
            if count == 0 {
                counts.removeValue(forKey: previous)
                events.append(.up(previous))
            } else {
                counts[previous] = count
            }
        }
        if let lane {
            lanes[finger] = lane
            let previous = counts[lane, default: 0]
            counts[lane] = previous + 1
            if previous == 0 { events.append(.down(lane)) }
        }
        return events
    }

    mutating func clear() {
        lanes.removeAll(keepingCapacity: true)
        counts.removeAll(keepingCapacity: true)
    }
}

func padSlideTransitions(
    enabled: Bool, geometry: PadGeometry, from start: CGPoint, to end: CGPoint
) -> [Int?] {
    enabled ? geometry.crossedLanes(from: start, to: end) : []
}
