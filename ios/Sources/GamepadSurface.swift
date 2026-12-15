import UIKit

final class GamepadSurface: UIView {
    var onFrame: ((GamepadFrame) -> Void)?
    var onTap: (() -> Void)?
    var connected = false {
        didSet { if oldValue != connected { clear(emit: false) } }
    }

    private enum Control: Equatable {
        case button(GamepadButton), stick(GamepadStick)
    }

    private struct Contact {
        let control: Control
        let anchor: CGPoint
        var axes = SIMD2<Int>.zero
    }

    private struct StickView {
        let ring: UIView
        let thumb: UILabel
    }

    private var buttons: [GamepadButton: UILabel] = [:]
    private var sticks: [GamepadStick: StickView] = [:]
    private var contacts: [UITouch: Contact] = [:]
    private var deckBounds = CGRect.null
    private var travel: CGFloat = 0

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        backgroundColor = .secondarySystemBackground
        layer.cornerRadius = 18
        layer.cornerCurve = .continuous
        clipsToBounds = true

        let arrows: [GamepadButton: String] = [.up: "↑", .down: "↓", .left: "←", .right: "→"]
        for button in GamepadButton.allCases {
            let label = makeLabel(arrows[button] ?? button.rawValue)
            buttons[button] = label
            showButton(button, pressed: false)
        }
        for stick in GamepadStick.allCases {
            let ring = UIView()
            ring.isUserInteractionEnabled = false
            ring.backgroundColor = .systemBackground
            ring.layer.borderColor = UIColor.white.withAlphaComponent(0.18).cgColor
            ring.layer.borderWidth = 1
            addSubview(ring)
            let thumb = makeLabel(stick.rawValue)
            thumb.backgroundColor = .tertiarySystemFill
            sticks[stick] = StickView(ring: ring, thumb: thumb)
        }
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    private func makeLabel(_ text: String) -> UILabel {
        let label = UILabel()
        label.text = text
        label.textAlignment = .center
        label.isUserInteractionEnabled = false
        label.layer.masksToBounds = true
        addSubview(label)
        return label
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        guard deckBounds != bounds else { return }
        clear(emit: true)
        deckBounds = bounds
        let unit = min(bounds.width / 16, bounds.height / 6.5)
        let origin = CGPoint(x: bounds.midX - 8 * unit, y: bounds.midY - 3.25 * unit)
        func center(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
            CGPoint(x: origin.x + x * unit, y: origin.y + y * unit)
        }
        func place(_ button: GamepadButton, _ x: CGFloat, _ y: CGFloat,
                   width: CGFloat = 1.05, height: CGFloat = 1.05, round: Bool = false) {
            guard let label = buttons[button] else { return }
            label.bounds = CGRect(x: 0, y: 0, width: width * unit, height: height * unit)
            label.center = center(x, y)
            label.layer.cornerRadius = (round ? 0.5 : 0.26) * height * unit
            label.font = .systemFont(ofSize: min(24, (width > 1.1 ? 0.35 : 0.48) * unit), weight: .semibold)
        }

        place(.lt, 1.45, 0.75, width: 2.3)
        place(.lb, 4, 0.75, width: 2.3)
        place(.rb, 12, 0.75, width: 2.3)
        place(.rt, 14.55, 0.75, width: 2.3)
        place(.back, 7.1, 2.1, width: 1.55, height: 0.85)
        place(.start, 8.9, 2.1, width: 1.55, height: 0.85)
        place(.up, 2.45, 1.95)
        place(.down, 2.45, 4.15)
        place(.left, 1.35, 3.05)
        place(.right, 3.55, 3.05)
        place(.y, 13.55, 1.95, round: true)
        place(.a, 13.55, 4.15, round: true)
        place(.x, 12.45, 3.05, round: true)
        place(.b, 14.65, 3.05, round: true)

        travel = 0.92 * unit
        for (stick, views) in sticks {
            let radius = 1.4 * unit
            views.ring.bounds = CGRect(x: 0, y: 0, width: 2 * radius, height: 2 * radius)
            views.ring.center = center(stick == .left ? 5.45 : 10.55, 4.8)
            views.ring.layer.cornerRadius = radius
            views.thumb.bounds = CGRect(x: 0, y: 0, width: 0.92 * unit, height: 0.92 * unit)
            views.thumb.layer.cornerRadius = 0.46 * unit
            views.thumb.font = .systemFont(ofSize: min(20, 0.38 * unit), weight: .semibold)
            showStick(stick, axes: .zero, held: false)
        }
    }

    private func showButton(_ button: GamepadButton, pressed: Bool) {
        buttons[button]?.backgroundColor = pressed ? .systemMint : .tertiarySystemFill
        buttons[button]?.textColor = pressed ? .black : .label
    }

    private func showStick(_ stick: GamepadStick, axes: SIMD2<Int>, held: Bool) {
        guard let views = sticks[stick] else { return }
        let scale = travel / CGFloat(GamepadFrame.axisLimit)
        views.thumb.center = CGPoint(x: views.ring.center.x + scale * CGFloat(axes.x),
                                     y: views.ring.center.y + scale * CGFloat(axes.y))
        views.thumb.backgroundColor = held ? .systemMint : .tertiarySystemFill
        views.thumb.textColor = held ? .black : .label
    }

    private func control(at point: CGPoint) -> Control? {
        for (button, label) in buttons where label.frame.contains(point) { return .button(button) }
        for (stick, views) in sticks {
            let center = views.ring.center
            if hypot(point.x - center.x, point.y - center.y) < views.ring.bounds.width / 2 {
                return .stick(stick)
            }
        }
        return nil
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches.sorted(by: { $0.timestamp < $1.timestamp }) {
            guard connected else { return }
            let point = touch.location(in: self)
            guard let control = control(at: point), !contacts.values.contains(where: { $0.control == control }) else { continue }
            contacts[touch] = Contact(control: control, anchor: point)
            switch control {
            case let .button(button):
                showButton(button, pressed: true)
                onFrame?(.button(button, true))
                if connected { onTap?() }
            case let .stick(stick):
                showStick(stick, axes: .zero, held: true)
            }
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            guard var contact = contacts[touch], case let .stick(stick) = contact.control else { continue }
            let axes = GamepadFrame.axes(from: contact.anchor, to: touch.location(in: self), radius: travel)
            guard axes != contact.axes else { continue }
            contact.axes = axes
            contacts[touch] = contact
            showStick(stick, axes: axes, held: true)
            onFrame?(.stick(stick, axes))
        }
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            guard let contact = contacts.removeValue(forKey: touch) else { continue }
            release(contact, emit: true)
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        clear(emit: true)
    }

    func clear(emit: Bool) {
        guard !contacts.isEmpty else { return }
        let released = contacts
        contacts.removeAll()
        for contact in released.values { release(contact, emit: emit) }
    }

    private func release(_ contact: Contact, emit: Bool) {
        switch contact.control {
        case let .button(button):
            showButton(button, pressed: false)
            if emit { onFrame?(.button(button, false)) }
        case let .stick(stick):
            showStick(stick, axes: .zero, held: false)
            if emit && contact.axes != .zero { onFrame?(.stick(stick, .zero)) }
        }
    }
}
