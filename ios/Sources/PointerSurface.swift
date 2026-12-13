import UIKit

final class PointerSurface: UIView {
    var onFrame: ((PointerFrame) -> Void)?
    var onDown: ((String) -> Void)?
    var onUp: ((String) -> Void)?
    var onReset: (() -> Void)?
    var mode: PointerMode = .keyboard {
        didSet {
            clear(emit: false)
            buttons.isHidden = mode != .trackpad
            hint.text = mode == .trackpad ? "One finger to move · Two to scroll" : "Touch to move and press · Lift to release"
            setNeedsLayout()
        }
    }

    private let area = PointerTouchArea()
    private let hint = UILabel()
    private let left = PointerButton(type: .system)
    private let right = PointerButton(type: .system)
    private let buttons = UIStackView()

    override init(frame: CGRect) {
        super.init(frame: frame)
        area.backgroundColor = UIColor(red: 0.12, green: 0.16, blue: 0.23, alpha: 1)
        area.layer.cornerRadius = 14
        area.layer.borderWidth = 1
        area.layer.borderColor = UIColor.white.withAlphaComponent(0.18).cgColor
        area.owner = self
        addSubview(area)
        hint.font = .preferredFont(forTextStyle: .subheadline)
        hint.adjustsFontSizeToFitWidth = true
        hint.minimumScaleFactor = 0.65
        hint.textColor = .secondaryLabel
        hint.textAlignment = .center
        hint.isUserInteractionEnabled = false
        area.addSubview(hint)
        buttons.axis = .horizontal
        buttons.spacing = 8
        buttons.distribution = .fillEqually
        addSubview(buttons)
        for (button, title, key) in [(left, "Left click / drag", "MouseL"), (right, "Right click", "MouseR")] {
            button.setTitle(title, for: .normal)
            button.titleLabel?.font = .preferredFont(forTextStyle: .subheadline)
            button.titleLabel?.adjustsFontSizeToFitWidth = true
            button.backgroundColor = .secondarySystemBackground
            button.layer.cornerRadius = 10
            button.accessibilityHint = "Tap to click. Hold while using the pad to drag."
            button.onChange = { [weak self] down in
                if down { self?.onDown?(key) } else { self?.onUp?(key) }
            }
            buttons.addArrangedSubview(button)
        }
        buttons.isHidden = true
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func layoutSubviews() {
        super.layoutSubviews()
        let footer = mode == .trackpad ? min(55, bounds.height * 0.35) : 0
        let nextArea = CGRect(x: 0, y: 0, width: bounds.width, height: max(0, bounds.height - footer))
        if area.frame != nextArea, area.isTracking || left.pressed || right.pressed {
            clear(emit: true)
        }
        area.frame = nextArea
        hint.frame = area.bounds.insetBy(dx: 10, dy: 6)
        buttons.frame = CGRect(x: 0, y: max(0, bounds.height - footer + 6), width: bounds.width, height: max(0, footer - 6))
    }

    func clear(emit: Bool) {
        area.clear()
        left.clear()
        right.clear()
        if emit { onReset?() }
    }
}

private final class PointerTouchArea: UIView {
    weak var owner: PointerSurface?
    private var contacts: [UITouch: CGPoint] = [:]
    private var motion = TrackpadMotion<UITouch>()
    private var pen: UITouch?
    var isTracking: Bool { !contacts.isEmpty || pen != nil }

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isExclusiveTouch = false
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func clear() {
        contacts.removeAll(keepingCapacity: true)
        motion.reset()
        pen = nil
    }

    private func sendPosition(_ point: CGPoint) {
        if let frame = PointerFrame.tabletPosition(point, in: bounds) { owner?.onFrame?(frame) }
    }

    private func sendMotion() {
        if let frame = motion.update(contacts) { owner?.onFrame?(frame) }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        switch owner?.mode {
        case .tablet:
            guard pen == nil, bounds.width > 0, bounds.height > 0,
                  let first = touches.min(by: { $0.timestamp < $1.timestamp }) else { return }
            pen = first
            sendPosition(first.location(in: self))
            if pen === first { owner?.onDown?("MouseL") }
        case .trackpad:
            for touch in touches { contacts[touch] = touch.location(in: self) }
            sendMotion()
        default: break
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        switch owner?.mode {
        case .tablet:
            guard let pen, touches.contains(pen) else { return }
            for sample in (event?.coalescedTouches(for: pen) ?? [pen]).suffix(4) {
                guard self.pen === pen else { return }
                sendPosition(sample.location(in: self))
            }
        case .trackpad:
            for touch in touches where contacts[touch] != nil { contacts[touch] = touch.location(in: self) }
            sendMotion()
        default: break
        }
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        switch owner?.mode {
        case .tablet:
            guard let pen, touches.contains(pen) else { return }
            sendPosition(pen.location(in: self))
            if self.pen === pen {
                self.pen = nil
                owner?.onUp?("MouseL")
            }
        case .trackpad:
            touchesMoved(touches, with: event)
            for touch in touches { contacts.removeValue(forKey: touch) }
            sendMotion()
        default: break
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        owner?.clear(emit: true)
    }
}

private final class PointerButton: UIButton {
    var onChange: ((Bool) -> Void)?
    private var finger: UITouch?
    var pressed: Bool { finger != nil }

    func clear() {
        finger = nil
        isHighlighted = false
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard finger == nil, let touch = touches.first else { return }
        finger = touch
        isHighlighted = true
        onChange?(true)
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard let finger, touches.contains(finger) else { return }
        clear()
        onChange?(false)
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        touchesEnded(touches, with: event)
    }

    override func accessibilityActivate() -> Bool {
        guard !pressed else { return false }
        onChange?(true)
        onChange?(false)
        return true
    }
}
