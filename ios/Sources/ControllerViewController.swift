import UIKit

final class ControllerViewController: UIViewController {
    private let transport = ControllerTransport()
    private let surface = PadSurface()
    private let status = UILabel()
    private let code = UILabel()
    private let picker = UISegmentedControl(items: ["4K", "7K", "Taiko"])
    private let slideButton = UIButton(type: .system)
    private var wasConnected = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 0.05, green: 0.07, blue: 0.10, alpha: 1)
        view.tintColor = UIColor(red: 0.64, green: 0.96, blue: 0.87, alpha: 1)
        overrideUserInterfaceStyle = .dark

        let title = UILabel()
        title.text = "OpenController"
        title.font = .preferredFont(forTextStyle: .headline)
        title.textColor = .white
        title.adjustsFontSizeToFitWidth = true
        title.minimumScaleFactor = 0.7
        status.text = "USB listener paused"
        status.font = .preferredFont(forTextStyle: .caption1)
        status.textColor = .secondaryLabel
        status.adjustsFontSizeToFitWidth = true
        status.minimumScaleFactor = 0.7

        code.text = "Pair  " + transport.code
        code.font = .monospacedDigitSystemFont(ofSize: 16, weight: .semibold)
        code.textColor = view.tintColor
        code.accessibilityLabel = "Pairing code " + transport.code.map(String.init).joined(separator: " ")
        code.setContentCompressionResistancePriority(.required, for: .horizontal)

        picker.selectedSegmentIndex = 0
        picker.accessibilityLabel = "Layout"
        picker.addTarget(self, action: #selector(switchLayout), for: .valueChanged)
        picker.widthAnchor.constraint(greaterThanOrEqualToConstant: 94).isActive = true

        slideButton.addTarget(self, action: #selector(toggleSliding), for: .touchUpInside)
        slideButton.titleLabel?.font = .preferredFont(forTextStyle: .caption1)
        slideButton.accessibilityLabel = "Slide across pads"
        slideButton.setContentCompressionResistancePriority(.required, for: .horizontal)
        slideButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true

        let identity = UIStackView(arrangedSubviews: [title, status])
        identity.axis = .vertical
        identity.spacing = 2
        let spacer = UIView()
        let header = UIStackView(arrangedSubviews: [identity, spacer, code, picker, slideButton])
        header.axis = .horizontal
        header.spacing = 9
        header.alignment = .center

        let headerGlass = makeHeaderGlass()
        headerGlass.translatesAutoresizingMaskIntoConstraints = false
        header.translatesAutoresizingMaskIntoConstraints = false
        surface.translatesAutoresizingMaskIntoConstraints = false
        headerGlass.contentView.addSubview(header)
        view.addSubview(headerGlass)
        view.addSubview(surface)

        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            headerGlass.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 6),
            headerGlass.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -6),
            headerGlass.topAnchor.constraint(equalTo: safe.topAnchor, constant: 3),
            header.leadingAnchor.constraint(equalTo: headerGlass.contentView.leadingAnchor, constant: 16),
            header.trailingAnchor.constraint(equalTo: headerGlass.contentView.trailingAnchor, constant: -14),
            header.topAnchor.constraint(equalTo: headerGlass.contentView.topAnchor, constant: 7),
            header.bottomAnchor.constraint(equalTo: headerGlass.contentView.bottomAnchor, constant: -7),
            surface.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 4),
            surface.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -4),
            surface.topAnchor.constraint(equalTo: headerGlass.bottomAnchor, constant: 8),
            surface.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -4)
        ])

        surface.onDown = { [weak self] key in self?.transport.down(key) }
        surface.onUp = { [weak self] key in self?.transport.up(key) }
        surface.onReset = { [weak self] in self?.transport.releaseAll() }
        transport.onStatus = { [weak self] message, connected in
            guard let self else { return }
            self.status.text = message
            self.status.textColor = connected ? self.view.tintColor : .secondaryLabel
            if connected != self.wasConnected {
                self.wasConnected = connected
                // Do not carry pads pressed before pairing across the handshake.
                self.surface.clear(emit: false)
            }
        }

        applyLayout(index: 0)
    }

    private func makeHeaderGlass() -> UIVisualEffectView {
        let result: UIVisualEffectView
        if UIAccessibility.isReduceTransparencyEnabled {
            result = UIVisualEffectView(effect: nil)
            result.contentView.backgroundColor = .secondarySystemBackground
        } else if #available(iOS 26.0, *) {
            let effect = UIGlassEffect(style: .regular)
            result = UIVisualEffectView(effect: effect)
            result.cornerConfiguration = .capsule()
            return result
        } else {
            result = UIVisualEffectView(effect: UIBlurEffect(style: .systemThinMaterial))
        }
        result.layer.cornerRadius = 22
        result.layer.cornerCurve = .continuous
        result.clipsToBounds = true
        return result
    }

    override var prefersHomeIndicatorAutoHidden: Bool { true }

    func resumeInput() {
        loadViewIfNeeded()
        transport.start()
    }

    func suspendInput() {
        guard isViewLoaded else { return }
        transport.stop()
        surface.clear(emit: false)
    }

    @objc private func switchLayout() { applyLayout(index: picker.selectedSegmentIndex) }

    private func slidePreferenceKey(_ index: Int) -> String {
        "slideAcrossPads." + (index == 2 ? "taiko" : index == 1 ? "mania7k" : "mania4k")
    }

    private func setSliding(_ enabled: Bool) {
        surface.sliding = enabled
        slideButton.setTitle(enabled ? "Slide: On" : "Slide: Off", for: .normal)
        slideButton.accessibilityValue = enabled ? "On" : "Off"
    }

    @objc private func toggleSliding() {
        let enabled = !surface.sliding
        UserDefaults.standard.set(enabled, forKey: slidePreferenceKey(picker.selectedSegmentIndex))
        setSliding(enabled)
    }

    private func applyLayout(index: Int) {
        setSliding(UserDefaults.standard.bool(forKey: slidePreferenceKey(index)))
        if index == 2 {
            surface.setKeys(TaikoGeometry.keys, taiko: true)
            return
        }
        let keys = index == 1 ? ["KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL"] :
            ["KeyD", "KeyF", "KeyJ", "KeyK"]
        surface.setKeys(keys)
    }
}

private final class PadSurface: UIView {
    var onDown: ((String) -> Void)?
    var onUp: ((String) -> Void)?
    var onReset: (() -> Void)?

    private var keys: [String] = []
    private var padViews: [UILabel] = []
    private var isTaiko = false
    private var drumLayers: [CAShapeLayer] = []
    private var samples: [UITouch: CGPoint] = [:]
    private var ownership = PadOwnership<UITouch>()
    var sliding = false {
        didSet { if oldValue != sliding { clear(emit: true) } }
    }
    private var geometry: PadGeometry { PadGeometry(bounds: bounds, keyCount: keys.count, taiko: isTaiko) }
    private var previousLayoutBounds = CGRect.null

    override init(frame: CGRect = .zero) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isExclusiveTouch = false
        backgroundColor = .clear
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func setKeys(_ keys: [String], taiko: Bool = false) {
        clear(emit: true)
        self.keys = keys
        isTaiko = taiko
        drumLayers.forEach { $0.removeFromSuperlayer() }
        drumLayers = taiko ? keys.map { _ in
            let shape = CAShapeLayer()
            shape.strokeColor = UIColor(white: 0.10, alpha: 1).cgColor
            shape.lineWidth = 2
            layer.addSublayer(shape)
            return shape
        } : []
        padViews.forEach { $0.removeFromSuperview() }
        padViews = keys.map { key in
            let label = UILabel()
            label.text = key == "Space" ? "Space" : String(key.suffix(1))
            label.textAlignment = .center
            label.font = .monospacedSystemFont(ofSize: 24, weight: .semibold)
            label.textColor = .white
            label.layer.cornerRadius = 10
            label.layer.masksToBounds = true
            label.isUserInteractionEnabled = false
            addSubview(label)
            return label
        }
        for lane in keys.indices { refresh(lane) }
        setNeedsLayout()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        if previousLayoutBounds != bounds {
            if !samples.isEmpty { clear(emit: true) }
            previousLayoutBounds = bounds
        }
        guard !keys.isEmpty else { return }
        if isTaiko {
            layoutDrum()
            return
        }
        let width = bounds.width / CGFloat(keys.count)
        for (i, label) in padViews.enumerated() {
            let lane = CGRect(x: CGFloat(i) * width, y: 0, width: width, height: bounds.height)
            // Visual gutters are not dead zones; hit testing uses the full lanes.
            label.frame = lane.insetBy(dx: 2, dy: 0)
        }
    }

    private func layoutDrum() {
        let drum = TaikoGeometry(bounds: bounds)
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        for lane in padViews.indices {
            let left = TaikoGeometry.isLeft(lane)
            let rim = TaikoGeometry.isRim(lane)
            let start: CGFloat = left ? .pi : .pi * 1.5
            let end = left ? .pi * 1.5 : .pi * 2
            let outer = rim ? drum.radius : drum.innerRadius
            let inner = rim ? drum.innerRadius : 0
            let path = UIBezierPath(arcCenter: drum.center, radius: outer, startAngle: start, endAngle: end, clockwise: true)
            if rim {
                path.addLine(to: CGPoint(x: drum.center.x + inner * cos(end), y: drum.center.y + inner * sin(end)))
                path.addArc(withCenter: drum.center, radius: inner, startAngle: end, endAngle: start, clockwise: false)
            } else {
                path.addLine(to: drum.center)
            }
            path.close()
            drumLayers[lane].path = path.cgPath
            let angle = (start + end) / 2
            let labelRadius = rim ? (inner + outer) / 2 : outer * 0.57
            let label = padViews[lane]
            label.bounds = CGRect(x: 0, y: 0, width: 40, height: 34)
            label.center = CGPoint(x: drum.center.x + labelRadius * cos(angle), y: drum.center.y + labelRadius * sin(angle))
        }
        CATransaction.commit()
    }

    private func refresh(_ lane: Int) {
        guard padViews.indices.contains(lane) else { return }
        let pressed = ownership.isHeld(lane)
        if isTaiko {
            let rim = TaikoGeometry.isRim(lane)
            let resting = rim ? UIColor(red: 0.09, green: 0.40, blue: 0.69, alpha: 1) :
                UIColor(red: 0.73, green: 0.22, blue: 0.17, alpha: 1)
            let highlight = rim ? UIColor(red: 0.39, green: 0.83, blue: 1, alpha: 1) :
                UIColor(red: 1, green: 0.67, blue: 0.38, alpha: 1)
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            drumLayers[lane].fillColor = (pressed ? highlight : resting).cgColor
            CATransaction.commit()
            padViews[lane].backgroundColor = .clear
            padViews[lane].textColor = pressed ? .black : .white
            return
        }
        let isCenter = keys[lane] == "Space"
        padViews[lane].backgroundColor = pressed ?
            UIColor(red: 0.46, green: 0.88, blue: 0.76, alpha: 1) :
            isCenter ? UIColor(red: 0.19, green: 0.27, blue: 0.34, alpha: 1) :
            UIColor(red: 0.13, green: 0.17, blue: 0.23, alpha: 1)
        padViews[lane].textColor = pressed ? .black : .white
    }

    func clear(emit: Bool) {
        samples.removeAll(keepingCapacity: true)
        ownership.clear()
        for lane in keys.indices { refresh(lane) }
        if emit { onReset?() }
    }

    private func assign(_ touch: UITouch, to lane: Int?) {
        let events = ownership.assign(touch, to: lane)
        for event in events {
            switch event {
            case .down(let lane):
                refresh(lane)
                onDown?(keys[lane])
            case .up(let lane):
                refresh(lane)
                onUp?(keys[lane])
            }
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches where samples[touch] == nil {
            let point = touch.location(in: self)
            let lane = geometry.lane(at: point)
            guard lane != nil || sliding else { continue }
            samples[touch] = point
            assign(touch, to: lane)
        }
    }

    private func sweep(_ touches: Set<UITouch>, event: UIEvent?) {
        guard sliding else { return }
        let ordered = touches.flatMap { touch in
            (event?.coalescedTouches(for: touch) ?? []).map { (touch, $0) } + [(touch, touch)]
        }.enumerated().sorted {
            let left = $0.element.1.timestamp
            let right = $1.element.1.timestamp
            return left == right ? $0.offset < $1.offset : left < right
        }
        for (_, (touch, sample)) in ordered {
            guard let previous = samples[touch] else { continue }
            let point = sample.location(in: self)
            for lane in padSlideTransitions(enabled: sliding, geometry: geometry, from: previous, to: point) {
                assign(touch, to: lane)
            }
            if samples[touch] != nil { samples[touch] = point }
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        sweep(touches, event: event)
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        sweep(touches, event: event)
        for touch in touches where samples.removeValue(forKey: touch) != nil {
            assign(touch, to: nil)
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        clear(emit: true)
    }
}
