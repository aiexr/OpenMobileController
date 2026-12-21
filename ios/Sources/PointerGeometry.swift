import Foundation
import CoreGraphics

enum PointerMode: Equatable {
    case keyboard, trackpad, tablet, gamepad, midi, slider, orbit

    var protocolName: String {
        switch self {
        case .keyboard, .midi: return "OC1"
        case .trackpad, .tablet: return "OC2"
        case .gamepad: return "OCG"
        case .slider: return "OCS"
        case .orbit: return "OCT"
        }
    }

    func greeting(code: String) -> String { "\(protocolName) \(code)\n" }

    private var previewName: String {
        switch self {
        case .keyboard: return "keyboard"
        case .trackpad: return "trackpad"
        case .tablet: return "tablet"
        case .gamepad: return "gamepad"
        case .midi: return "midi"
        case .slider: return "slider"
        case .orbit: return "orbit"
        }
    }

    enum Pairing: Equatable { case waiting, rejected, accepted(String) }

    // Auto discovery is authenticated by the same code as explicit pairing.
    // Never return the selected mode, or start the input stream, on a prefix.
    func pairing(_ received: Data, code: String) -> Pairing {
        let exact = Data(greeting(code: code).utf8)
        let auto = Data("OCA \(code)\n".utf8)
        // A keyboard receiver must reject a MIDI stream before the first note.
        if received == exact { return .accepted(self == .midi ? "OK midi\n" : "OK\n") }
        if received == auto { return .accepted("OK \(previewName)\n") }
        return exact.starts(with: received) || auto.starts(with: received) ? .waiting : .rejected
    }
}

enum GamepadButton: String, CaseIterable {
    case a = "A", b = "B", x = "X", y = "Y"
    case lb = "LB", rb = "RB", lt = "LT", rt = "RT"
    case back = "BACK", start = "START"
    case up = "UP", down = "DOWN", left = "LEFT", right = "RIGHT"
}

enum GamepadStick: String, CaseIterable {
    case left = "L", right = "R"
}

enum GamepadFrame: Equatable {
    case button(GamepadButton, Bool)
    case stick(GamepadStick, SIMD2<Int>)

    static let axisLimit = 32767

    var wire: String {
        switch self {
        case let .button(button, pressed):
            return "B \(button.rawValue) \(pressed ? 1 : 0)\n"
        case let .stick(stick, axes):
            func clamp(_ value: Int) -> Int {
                min(Self.axisLimit, max(-Self.axisLimit, value))
            }
            return "J \(stick.rawValue) \(clamp(axes.x)) \(clamp(axes.y))\n"
        }
    }

    static func axes(from anchor: CGPoint, to point: CGPoint, radius: CGFloat) -> SIMD2<Int> {
        let x = point.x - anchor.x
        let y = point.y - anchor.y
        guard x.isFinite, y.isFinite, radius.isFinite, radius > 0 else { return .zero }
        let distance = max(radius, hypot(x, y))
        let scale = CGFloat(axisLimit)
        return SIMD2(Int((x / distance * scale).rounded()), Int((y / distance * scale).rounded()))
    }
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

/// Only the latest unsent hover matters. Touches use the regular, ordered input path.
struct PencilHover {
    private var pending: PointerFrame?
    private var lastSent: PointerFrame?

    static func enabled(mode: PointerMode, connected: Bool, optedIn: Bool, available: Bool) -> Bool {
        mode == .tablet && connected && optedIn && available
    }

    static func position(_ point: CGPoint, in activeArea: CGRect, touching: Bool) -> PointerFrame? {
        guard !touching, activeArea.contains(point) else { return nil }
        return PointerFrame.tabletPosition(point, in: activeArea)
    }

    mutating func update(_ frame: PointerFrame?) {
        guard case .absolute = frame else {
            self = Self()
            return
        }
        pending = frame == lastSent ? nil : frame
    }

    mutating func takeIfReady(pendingSends: Int) -> PointerFrame? {
        guard pendingSends == 0, let frame = pending else { return nil }
        pending = nil
        lastSent = frame
        return frame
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

enum TrackpadClick: Equatable {
    case primary, secondary
    var key: String { self == .primary ? "MouseL" : "MouseR" }
}

/// A tap must finish without becoming motion; never turn a scroll or a canceled touch into a click.
struct TrackpadTap<Finger: Hashable> {
    private var starts: [Finger: CGPoint] = [:]
    private var active: Set<Finger> = []
    private var firstTime: TimeInterval = 0
    private var valid = true

    var couldClick: Bool { valid }

    mutating func cancelClick() { if !active.isEmpty { valid = false } }

    mutating func begin(_ id: Finger, at point: CGPoint, time: TimeInterval, blocked: Bool) {
        if active.isEmpty {
            reset()
            firstTime = time
        } else if active.count != starts.count || time - firstTime > 0.12 {
            valid = false
        }
        active.insert(id)
        starts[id] = point
        if blocked || starts.count > 2 { valid = false }
    }

    mutating func move(_ id: Finger, to point: CGPoint, blocked: Bool) {
        guard active.contains(id), let start = starts[id] else { return }
        if blocked || hypot(point.x - start.x, point.y - start.y) > 6 { valid = false }
    }

    mutating func end(_ id: Finger, at point: CGPoint, time: TimeInterval, blocked: Bool) -> TrackpadClick? {
        guard active.contains(id) else { return nil }
        move(id, to: point, blocked: blocked)
        active.remove(id)
        guard active.isEmpty else { return nil }
        defer { reset() }
        guard valid, time - firstTime <= 0.25 else { return nil }
        return starts.count == 2 ? .secondary : .primary
    }

    mutating func reset() {
        starts.removeAll(keepingCapacity: true)
        active.removeAll(keepingCapacity: true)
        firstTime = 0
        valid = true
    }
}

/// Fractions relative to the available screen, with the offsets spanning the unused space.
struct TabletArea: Equatable {
    var width: CGFloat = 1
    var height: CGFloat = 1
    var horizontal: CGFloat = 0.5
    var vertical: CGFloat = 0.5

    func frame(in bounds: CGRect) -> CGRect {
        func fraction(_ value: CGFloat, minimum: CGFloat = 0) -> CGFloat {
            value.isFinite ? min(1, max(minimum, value)) : 1
        }
        let w = bounds.width * fraction(width, minimum: 0.15)
        let h = bounds.height * fraction(height, minimum: 0.15)
        return CGRect(x: bounds.minX + (bounds.width - w) * fraction(horizontal),
                      y: bounds.minY + (bounds.height - h) * fraction(vertical),
                      width: w, height: h)
    }
}

struct GyroCursorMotion {
    private var timestamp: TimeInterval?
    private var remainder = CGPoint.zero
    private var screenRightSign: Double?

    mutating func update(time: TimeInterval, rotation: SIMD3<Double>, gravity: SIMD3<Double>,
                         screenRight: Double, sensitivity: Double) -> PointerFrame? {
        guard time.isFinite, sensitivity.isFinite,
              [rotation.x, rotation.y, rotation.z, gravity.x, gravity.y, gravity.z].allSatisfy(\.isFinite) else {
            self = Self()
            return nil
        }
        let dt = timestamp.map { time - $0 } ?? 0
        timestamp = time
        guard screenRightSign == screenRight, dt > 0, dt < 0.1 else {
            screenRightSign = screenRight
            remainder = .zero
            return nil
        }
        let gravityLength = sqrt(gravity.x * gravity.x + gravity.y * gravity.y + gravity.z * gravity.z)
        guard gravityLength > 0.5, gravityLength < 1.5 else { return nil }
        let yaw = -(rotation.x * gravity.x + rotation.y * gravity.y + rotation.z * gravity.z) / gravityLength
        let pitch = rotation.y * screenRight
        func damp(_ rate: Double) -> Double {
            min(8, max(-8, rate > 0 ? max(0, rate - 0.035) : min(0, rate + 0.035)))
        }
        let gain = min(2, max(0.5, sensitivity)) * 600 * min(dt, 1 / 30)
        let x = remainder.x + damp(yaw) * gain
        let y = remainder.y + damp(pitch) * gain
        let dx = Int(min(160, max(-160, x)))
        let dy = Int(min(160, max(-160, y)))
        remainder = CGPoint(x: x.truncatingRemainder(dividingBy: 1), y: y.truncatingRemainder(dividingBy: 1))
        return dx == 0 && dy == 0 ? nil : .move(dx, dy)
    }
}
