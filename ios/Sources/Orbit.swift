import Foundation
import CoreGraphics

/// A square viewport keeps the circular guide aligned with a square playfield.
struct OrbitTouches<Finger: Hashable> {
    private var ids: [Finger: Int] = [:]
    private(set) var contacts: [Int: CGPoint] = [:]

    static func viewport(in bounds: CGRect) -> CGRect {
        let side = min(bounds.width, bounds.height)
        return CGRect(x: bounds.midX - side / 2, y: bounds.midY - side / 2, width: side, height: side)
    }

    mutating func begin(_ finger: Finger, at point: CGPoint, in area: CGRect) -> Bool {
        guard area.width > 0, hypot(point.x - area.midX, point.y - area.midY) <= area.width / 2,
              ids[finger] == nil, let id = (0..<10).first(where: { contacts[$0] == nil }) else { return false }
        ids[finger] = id
        contacts[id] = point
        return true
    }

    mutating func move(_ finger: Finger, to point: CGPoint, in area: CGRect) {
        guard let id = ids[finger], point.x.isFinite, point.y.isFinite else { return }
        let dx = point.x - area.midX, dy = point.y - area.midY
        let radius = area.width / 2
        let distance = hypot(dx, dy)
        if distance > radius {
            contacts[id] = CGPoint(x: area.midX + dx * radius / distance, y: area.midY + dy * radius / distance)
        } else {
            contacts[id] = point
        }
    }

    mutating func end(_ finger: Finger) {
        if let id = ids.removeValue(forKey: finger) { contacts.removeValue(forKey: id) }
    }

    func wire(in area: CGRect) -> String {
        // One F terminates a snapshot. Fingers absent from the snapshot lift together.
        var frame = ""
        for id in contacts.keys.sorted() {
            guard let point = contacts[id],
                  case let .absolute(x, y) = PointerFrame.tabletPosition(point, in: area) else { continue }
            frame += "T \(id) \(x) \(y)\n"
        }
        return frame + "F\n"
    }
}

#if canImport(UIKit)
import UIKit

final class OrbitSurface: UIView {
    var onFrame: ((String) -> Void)?
    var onTap: (() -> Void)?
    private var fingers = OrbitTouches<ObjectIdentifier>()
    private var area = CGRect.zero
    private var lastFrame = "F\n"

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        backgroundColor = .black
        contentMode = .redraw
        accessibilityLabel = "Orbit multitouch surface"
        accessibilityTraits = .allowsDirectInteraction
        isAccessibilityElement = true
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func layoutSubviews() {
        super.layoutSubviews()
        let next = OrbitTouches<ObjectIdentifier>.viewport(in: bounds.insetBy(dx: 4, dy: 4))
        if area != next {
            clear(emit: true)
            area = next
            setNeedsDisplay()
        }
    }

    func clear(emit: Bool) {
        fingers = OrbitTouches()
        if emit && lastFrame != "F\n" { onFrame?("R\n") }
        lastFrame = "F\n"
        setNeedsDisplay()
    }

    private func publish() {
        let frame = fingers.wire(in: area)
        guard frame != lastFrame else { return }
        lastFrame = frame
        onFrame?(frame)
        setNeedsDisplay()
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        var tapped = false
        for touch in touches {
            if fingers.begin(ObjectIdentifier(touch), at: touch.location(in: self), in: area) { tapped = true }
        }
        if tapped { onTap?() }
        publish()
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            fingers.move(ObjectIdentifier(touch), to: touch.location(in: self), in: area)
        }
        publish()
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        touchesMoved(touches, with: event)
        for touch in touches { fingers.end(ObjectIdentifier(touch)) }
        publish()
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        clear(emit: true)
    }

    override func draw(_ rect: CGRect) {
        guard area.width > 0 else { return }
        let center = CGPoint(x: area.midX, y: area.midY)
        let radius = area.width / 2
        let step = CGFloat.pi / 4
        let points = fingers.contacts.values
        UIColor(white: 0.075, alpha: 1).setFill()
        UIBezierPath(ovalIn: area).fill()
        for index in 0..<8 {
            let start = CGFloat(index) * step - .pi / 2
            let angle = start + step / 2
            let active = points.contains { point in
                let x = point.x - center.x, y = point.y - center.y
                let distance = hypot(x, y)
                return distance >= radius * 0.64 && x * cos(angle) + y * sin(angle) >= distance * cos(step / 2)
            }
            let segment = UIBezierPath(arcCenter: center, radius: radius * 0.82,
                                       startAngle: start + 0.017, endAngle: start + step - 0.017, clockwise: true)
            segment.lineWidth = radius * 0.34
            (active ? UIColor.systemTeal : UIColor(red: 0.12, green: 0.20, blue: 0.29, alpha: 1)).setStroke()
            segment.stroke()
            let marker = CGPoint(x: center.x + radius * 0.82 * cos(angle), y: center.y + radius * 0.82 * sin(angle))
            let label = String(index + 1) as NSString
            let attrs: [NSAttributedString.Key: Any] = [
                .font: UIFont.monospacedDigitSystemFont(ofSize: max(12, radius * 0.09), weight: .semibold),
                .foregroundColor: active ? UIColor.black : UIColor.white
            ]
            let size = label.size(withAttributes: attrs)
            label.draw(at: CGPoint(x: marker.x - size.width / 2, y: marker.y - size.height / 2), withAttributes: attrs)
            let inner = CGPoint(x: center.x + radius * 0.41 * cos(angle), y: center.y + radius * 0.41 * sin(angle))
            let r = 0.13 * radius
            let guide = UIBezierPath(ovalIn: CGRect(x: inner.x - r, y: inner.y - r, width: 2*r, height: 2*r))
            UIColor.systemTeal.withAlphaComponent(0.6).setStroke()
            guide.lineWidth = 2
            guide.stroke()
        }
        UIColor.systemTeal.withAlphaComponent(0.3).setFill()
        UIBezierPath(ovalIn: area.insetBy(dx: radius * 0.84, dy: radius * 0.84)).fill()
        UIColor.white.setFill()
        for point in points {
            UIBezierPath(ovalIn: CGRect(x: point.x - 8, y: point.y - 8, width: 16, height: 16)).fill()
        }
    }
}
#endif
