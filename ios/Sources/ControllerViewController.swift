import UIKit

final class ControllerViewController: UIViewController {
    private let transport = ControllerTransport()
    private let surface = PadSurface()
    private let status = UILabel()
    private let code = UILabel()
    private let picker = UISegmentedControl(items: ["4K", "7K"])
    private var wasConnected = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 0.05, green: 0.07, blue: 0.10, alpha: 1)
        view.tintColor = UIColor(red: 0.64, green: 0.96, blue: 0.87, alpha: 1)
        overrideUserInterfaceStyle = .dark

        let title = UILabel()
        title.text = "Open Controller"
        title.font = .preferredFont(forTextStyle: .headline)
        title.textColor = .white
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

        let identity = UIStackView(arrangedSubviews: [title, status])
        identity.axis = .vertical
        identity.spacing = 2
        let spacer = UIView()
        let header = UIStackView(arrangedSubviews: [identity, spacer, code, picker])
        header.axis = .horizontal
        header.spacing = 13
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

    private func applyLayout(index: Int) {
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
    private var active: [UITouch: Int] = [:]
    private var counts: [Int: Int] = [:]

    override init(frame: CGRect = .zero) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isExclusiveTouch = false
        backgroundColor = .clear
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func setKeys(_ keys: [String]) {
        clear(emit: true)
        self.keys = keys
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
        guard !keys.isEmpty else { return }
        let width = bounds.width / CGFloat(keys.count)
        for (i, label) in padViews.enumerated() {
            let lane = CGRect(x: CGFloat(i) * width, y: 0, width: width, height: bounds.height)
            // Visual gutters are not dead zones; hit testing uses the full lanes.
            label.frame = lane.insetBy(dx: 2, dy: 0)
        }
    }

    private func refresh(_ lane: Int) {
        guard padViews.indices.contains(lane) else { return }
        let pressed = counts[lane, default: 0] > 0
        let isCenter = keys[lane] == "Space"
        padViews[lane].backgroundColor = pressed ?
            UIColor(red: 0.46, green: 0.88, blue: 0.76, alpha: 1) :
            isCenter ? UIColor(red: 0.19, green: 0.27, blue: 0.34, alpha: 1) :
            UIColor(red: 0.13, green: 0.17, blue: 0.23, alpha: 1)
        padViews[lane].textColor = pressed ? .black : .white
    }

    func clear(emit: Bool) {
        active.removeAll(keepingCapacity: true)
        counts.removeAll(keepingCapacity: true)
        for lane in keys.indices { refresh(lane) }
        if emit { onReset?() }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard !keys.isEmpty, bounds.width > 0 else { return }
        for touch in touches where active[touch] == nil {
            let p = touch.location(in: self)
            guard bounds.contains(p) else { continue }
            let lane = min(keys.count - 1, Int((p.x - bounds.minX) / bounds.width * CGFloat(keys.count)))
            active[touch] = lane
            let previous = counts[lane, default: 0]
            counts[lane] = previous + 1
            if previous == 0 {
                refresh(lane)
                onDown?(keys[lane])
            }
        }
    }

    // A finger owns the lane it began on until released. Moving across lanes
    // cannot release another finger's note or trigger a surprise press.
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {}

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            guard let lane = active.removeValue(forKey: touch) else { continue }
            let remaining = max(0, counts[lane, default: 1] - 1)
            counts[lane] = remaining
            if remaining == 0 {
                refresh(lane)
                onUp?(keys[lane])
            }
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        clear(emit: true)
    }
}
