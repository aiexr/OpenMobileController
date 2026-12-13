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
    var arcade: ArcadeGeometry? = nil

    func lane(at point: CGPoint) -> Int? {
        guard keyCount > 0, bounds.width > 0, bounds.height > 0, bounds.contains(point) else { return nil }
        if let arcade { return arcade.hitOrder.first { arcade.pads[$0].contains(point) } }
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
        if let arcade {
            for pad in arcade.pads {
                line(pad.minX - start.x, dx)
                line(pad.maxX - start.x, dx)
                line(pad.minY - start.y, dy)
                line(pad.maxY - start.y, dy)
            }
        } else if taiko {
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

struct ArcadeGeometry {
    enum Preset { case iidx, sdvx }
    struct Dial {
        let frame: CGRect
        let counterclockwise: String
        let clockwise: String
        let label: String
        var center: CGPoint { CGPoint(x: frame.midX, y: frame.midY) }

        func contains(_ point: CGPoint) -> Bool {
            let radius = frame.width / 2
            return radius > 0 && hypot(point.x - center.x, point.y - center.y) <= radius
        }

        func angle(at point: CGPoint) -> CGFloat? {
            let x = point.x - center.x, y = point.y - center.y
            guard hypot(x, y) >= frame.width * 0.055 else { return nil }
            return atan2(y, x)
        }
    }

    let keys: [String]
    let pads: [CGRect]
    let dials: [Dial]

    init(bounds: CGRect, preset: Preset, scratchRight: Bool) {
        let x = bounds.minX, y = bounds.minY, width = max(0, bounds.width), height = max(0, bounds.height)
        switch preset {
        case .iidx:
            keys = ["KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL"]
            let side = min(height * 0.90, width * 0.32)
            let gap = min(width * 0.03, 16)
            let deck = max(0, width - side - gap)
            let left = x + (scratchRight ? 0 : side + gap)
            let unit = deck / 4
            let lowerY = y + height * 0.35
            let darkHeight = height * 0.46
            pads = (0..<7).map { lane in
                if lane.isMultiple(of: 2) {
                    return CGRect(x: left + CGFloat(lane / 2) * unit + 2, y: lowerY,
                                  width: max(0, unit - 4), height: height * 0.64)
                }
                let narrow = unit * 0.83
                return CGRect(x: left + CGFloat((lane + 1) / 2) * unit - narrow / 2, y: y,
                              width: narrow, height: darkHeight)
            }
            dials = [Dial(frame: CGRect(x: scratchRight ? bounds.maxX - side : x, y: y + (height - side) / 2,
                                       width: side, height: side),
                          counterclockwise: "KeyQ", clockwise: "KeyE", label: "Scratch")]
        case .sdvx:
            keys = ["KeyD", "KeyF", "KeyJ", "KeyK", "KeyC", "KeyM"]
            let side = min(height * 0.35, width * 0.24)
            let deck = min(width * 0.96, height * 3.2)
            let left = x + (width - deck) / 2
            pads = (0..<4).map { lane in
                CGRect(x: left + CGFloat(lane) * deck / 4 + 2, y: y + height * 0.37,
                       width: max(0, deck / 4 - 4), height: height * 0.38)
            } + (0..<2).map { lane in
                CGRect(x: left + CGFloat(lane) * deck / 2 + 2, y: y + height * 0.77,
                       width: max(0, deck / 2 - 4), height: height * 0.225)
            }
            dials = [
                Dial(frame: CGRect(x: left, y: y, width: side, height: side),
                     counterclockwise: "KeyQ", clockwise: "KeyE", label: "VOL-L"),
                Dial(frame: CGRect(x: left + deck - side, y: y, width: side, height: side),
                     counterclockwise: "KeyU", clockwise: "KeyO", label: "VOL-R")
            ]
        }
    }

    var hitOrder: [Int] {
        // IIDX dark keys sit in front of the white key deck.
        keys.count == 7 ? [1, 3, 5, 0, 2, 4, 6] : Array(keys.indices)
    }
}

struct RotarySteps {
    private var lastAngle: CGFloat?
    private var detent = 0
    private(set) var travel: CGFloat = 0
    static let step = CGFloat.pi / 12

    mutating func update(angle: CGFloat?) -> Int {
        guard let angle, angle.isFinite else {
            // Break tracking if the finger crosses the center. Resume at the
            // next valid angle without inventing a half-turn.
            lastAngle = nil
            return 0
        }
        defer { lastAngle = angle }
        guard let previous = lastAngle else { return 0 }
        let raw = angle - previous
        travel += atan2(sin(raw), cos(raw))
        let angularPosition = travel / Self.step
        // Once a detent emits, reverse by a full step before emitting back.
        let next: Int
        let epsilon: CGFloat = 1e-9
        if angularPosition + epsilon >= CGFloat(detent) + 1 {
            next = Int((angularPosition + epsilon).rounded(.down))
        } else if angularPosition - epsilon <= CGFloat(detent) - 1 {
            next = Int((angularPosition - epsilon).rounded(.up))
        } else {
            return 0
        }
        defer { detent = next }
        return next - detent
    }
}

struct LaserSwipeSteps {
    private var remainder: CGFloat = 0

    mutating func update(deltaX: CGFloat, width: CGFloat, sensitivity: CGFloat) -> Int {
        let step = max(1, width / (12 * max(0.25, sensitivity)))
        let limit = step * 4
        remainder += min(limit, max(-limit, deltaX))
        let steps = max(-4, min(4, Int((remainder / step).rounded(.towardZero))))
        remainder -= CGFloat(steps) * step
        return steps
    }
}

enum LaserLever {
    static let deadZone: CGFloat = 0.12

    static func direction(for deflection: CGFloat) -> Int {
        guard abs(deflection) > deadZone else { return 0 }
        return deflection < 0 ? -1 : 1
    }

    static func deflection(deltaX: CGFloat, width: CGFloat, sensitivity: CGFloat) -> CGFloat {
        min(1, max(-1, deltaX / max(1, width * 0.38) * sensitivity))
    }

    static func interval(deflection: CGFloat) -> TimeInterval? {
        let strength = abs(deflection)
        guard direction(for: deflection) != 0 else { return nil }
        return 0.17 - TimeInterval(min(1, strength)) * 0.125
    }
}
