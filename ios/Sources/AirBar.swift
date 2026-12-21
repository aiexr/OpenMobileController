import Foundation
import CoreGraphics

struct SliderState: Equatable {
    var cells: UInt32 = 0
    var beams: UInt8 = 0

    // The slider API numbers the far right upper cell first, then the lower cell.
    func pressed(_ column: Int, lower: Bool) -> Bool {
        cells & (1 << (2 * (15 - column) + (lower ? 1 : 0))) != 0
    }

    func held(_ lane: Int) -> Bool {
        lane == 16 ? beams != 0 : pressed(lane, lower: true) || pressed(lane, lower: false)
    }

    var wire: String { String(format: "S %08X %02X\n", cells, beams) }
}

struct AirTouches<Finger: Hashable> {
    private struct Contact {
        var point: CGPoint
        var groundY: CGFloat
        var air = false
    }
    private var fingers: [Finger: Contact] = [:]
    private(set) var state = SliderState()

    mutating func begin(_ finger: Finger, at point: CGPoint, in bounds: CGRect) -> [SliderState] {
        guard bounds.contains(point) else { return [] }
        fingers[finger] = Contact(point: point, groundY: point.y)
        return update(in: bounds)
    }

    mutating func move(_ finger: Finger, to point: CGPoint, in bounds: CGRect) -> [SliderState] {
        guard var contact = fingers[finger], !bounds.isEmpty else { return [] }
        let lift = min(50, max(22, bounds.height * 0.14))
        let start = contact.point
        var changes: [SliderState] = []
        // Sample between UIKit points so a quick slide doesn't skip a narrow lane.
        let count = min(64, max(1, Int(ceil(abs(point.x - start.x) / bounds.width * 32))))
        for i in 1...count {
            let t = CGFloat(i) / CGFloat(count)
            contact.point = CGPoint(x: start.x + (point.x - start.x) * t, y: start.y + (point.y - start.y) * t)
            contact.groundY = max(contact.groundY, contact.point.y)
            let distance = contact.groundY - contact.point.y
            if distance >= lift { contact.air = true }
            if distance < lift * 0.55 { contact.air = false }
            fingers[finger] = contact
            changes += update(in: bounds)
        }
        return changes
    }

    mutating func end(_ finger: Finger, in bounds: CGRect) -> [SliderState] {
        fingers.removeValue(forKey: finger)
        return update(in: bounds)
    }

    private mutating func update(in bounds: CGRect) -> [SliderState] {
        guard !bounds.isEmpty else { return [] }
        var next = SliderState()
        for finger in fingers.values {
            if finger.air {
                let lift = (finger.groundY - finger.point.y) / bounds.height
                let levels = min(6, max(1, Int(lift * 12)))
                next.beams |= UInt8((1 << levels) - 1)
            } else if bounds.contains(finger.point) {
                let column = min(15, Int((finger.point.x - bounds.minX) * 16 / bounds.width))
                next.cells |= 1 << (2 * (15 - column) + (finger.point.y >= bounds.midY ? 1 : 0))
            }
        }
        guard next != state else { return [] }
        state = next
        return [next]
    }
}

#if canImport(UIKit)
import UIKit

final class AirBar: UIView {
    var onSlider: ((SliderState) -> Void)?
    var onKey: ((String, Bool) -> Void)?
    var onTap: (() -> Void)?
    private var touches = AirTouches<ObjectIdentifier>()
    private var sent = SliderState()
    private var keys = RhythmLayout.air.defaults
    private var native = false
    private var lastBounds = CGRect.null

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        backgroundColor = .black
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func configure(keys: [String], native: Bool) {
        clear(emit: true)
        self.keys = keys
        self.native = native
        setNeedsDisplay()
    }

    func clear(emit: Bool) {
        touches = AirTouches()
        if emit { send([SliderState()]) }
        sent = SliderState()
        setNeedsDisplay()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        if bounds != lastBounds {
            lastBounds = bounds
            clear(emit: true)
        }
    }

    private func send(_ changes: [SliderState]) {
        for next in changes where next != sent {
            let before = sent
            sent = next
            if native {
                onSlider?(next)
            } else {
                for down in [false, true] {
                    for i in keys.indices where next.held(i) == down && before.held(i) != down {
                        onKey?(keys[i], down)
                    }
                }
            }
            if before.beams == 0 && next.beams != 0 { onTap?() }
            setNeedsDisplay()
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            send(self.touches.begin(ObjectIdentifier(touch), at: touch.location(in: self), in: bounds))
            onTap?()
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            for sample in event?.coalescedTouches(for: touch) ?? [touch] {
                send(self.touches.move(ObjectIdentifier(touch), to: sample.location(in: self), in: bounds))
            }
        }
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            let id = ObjectIdentifier(touch)
            send(self.touches.move(id, to: touch.location(in: self), in: bounds))
            send(self.touches.end(id, in: bounds))
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches { send(self.touches.end(ObjectIdentifier(touch), in: bounds)) }
    }

    override func draw(_ rect: CGRect) {
        let width = bounds.width / 16
        for i in 0..<16 {
            let x = CGFloat(i) * width
            let color: UIColor = (i / 4).isMultiple(of: 2) ? .systemIndigo : .systemBlue
            for lower in [false, true] {
                let box = CGRect(x: x, y: lower ? bounds.midY : 0, width: width, height: bounds.height / 2)
                let active = native ? sent.pressed(i, lower: lower) : sent.held(i)
                (active ? UIColor.systemMint : color.withAlphaComponent(lower ? 0.48 : 0.33)).setFill()
                UIBezierPath(roundedRect: box.insetBy(dx: 1, dy: 1), cornerRadius: 4).fill()
            }
            let label = native ? String(i + 1) : RhythmBindings.label(keys[i])
            let style: [NSAttributedString.Key: Any] = [
                .font: UIFont.monospacedSystemFont(ofSize: min(18, width * (label == "Space" ? 0.28 : 0.5)), weight: .bold),
                .foregroundColor: UIColor.white
            ]
            let size = label.size(withAttributes: style)
            label.draw(at: CGPoint(x: x + (width - size.width) / 2, y: bounds.maxY - size.height - 12), withAttributes: style)
        }
        let message = native ? "↑ AIR" : "↑ AIR  ·  " + RhythmBindings.label(keys[16])
        let style: [NSAttributedString.Key: Any] = [.font: UIFont.boldSystemFont(ofSize: 14), .foregroundColor: UIColor.white]
        message.draw(at: CGPoint(x: bounds.midX - message.size(withAttributes: style).width / 2, y: 8), withAttributes: style)
        for i in 0..<6 {
            let active = sent.beams & (1 << i) != 0
            (active ? UIColor.systemMint : UIColor.white.withAlphaComponent(0.25)).setFill()
            UIBezierPath(roundedRect: CGRect(x: bounds.midX - 52 + CGFloat(i) * 18, y: 29, width: 14, height: 4), cornerRadius: 2).fill()
        }
    }
}
#endif
