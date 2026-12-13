import Foundation
import CoreGraphics

enum PointerMode: Equatable {
    case keyboard, trackpad, tablet

    var protocolName: String { self == .keyboard ? "OC1" : "OC2" }
    func greeting(code: String) -> String { "\(protocolName) \(code)\n" }
}

enum PointerFrame: Equatable {
    case move(Int, Int), scroll(Int, Int), absolute(Int, Int)

    private static func bounded(_ value: Int, _ limits: ClosedRange<Int>) -> Int {
        min(limits.upperBound, max(limits.lowerBound, value))
    }

    var wire: String {
        switch self {
        case .move(let x, let y):
            return "M \(Self.bounded(x, -2048...2048)) \(Self.bounded(y, -2048...2048))\n"
        case .scroll(let x, let y):
            return "S \(Self.bounded(x, -120...120)) \(Self.bounded(y, -120...120))\n"
        case .absolute(let x, let y):
            return "A \(Self.bounded(x, 0...9999)) \(Self.bounded(y, 0...9999))\n"
        }
    }

    static func tabletPosition(_ point: CGPoint, in bounds: CGRect) -> Self? {
        guard bounds.width > 0, bounds.height > 0, point.x.isFinite, point.y.isFinite else { return nil }
        func normalize(_ coordinate: CGFloat, origin: CGFloat, size: CGFloat) -> Int {
            Int((min(1, max(0, (coordinate - origin) / size)) * 9999).rounded())
        }
        return .absolute(normalize(point.x, origin: bounds.minX, size: bounds.width),
                         normalize(point.y, origin: bounds.minY, size: bounds.height))
    }
}

struct TrackpadMotion<Finger: Hashable> {
    private var fingers: Set<Finger> = []
    private var previous = CGPoint.zero
    private var remainder = CGPoint.zero

    mutating func update(_ contacts: [Finger: CGPoint]) -> PointerFrame? {
        guard (1...2).contains(contacts.count) else {
            reset()
            return nil
        }
        let next = Set(contacts.keys)
        let count = CGFloat(contacts.count)
        let center = contacts.values.reduce(CGPoint.zero) {
            CGPoint(x: $0.x + $1.x / count, y: $0.y + $1.y / count)
        }
        defer { previous = center }
        guard next == fingers else {
            fingers = next
            remainder = .zero
            return nil
        }
        let gain: CGFloat = contacts.count == 2 ? -1 / 18 : 1.35
        let limit: CGFloat = contacts.count == 2 ? 120 : 2048
        remainder.x += (center.x - previous.x) * gain
        remainder.y += (center.y - previous.y) * gain
        let x = Int(min(limit, max(-limit, remainder.x)).rounded(.towardZero))
        let y = Int(min(limit, max(-limit, remainder.y)).rounded(.towardZero))
        remainder.x.formTruncatingRemainder(dividingBy: 1)
        remainder.y.formTruncatingRemainder(dividingBy: 1)
        guard x != 0 || y != 0 else { return nil }
        return contacts.count == 2 ? .scroll(x, y) : .move(x, y)
    }

    mutating func reset() {
        fingers.removeAll(keepingCapacity: true)
        previous = .zero
        remainder = .zero
    }
}
