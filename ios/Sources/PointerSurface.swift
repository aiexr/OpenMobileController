import UIKit
import CoreMotion

final class PointerSurface: UIView {
    var onFrame: ((PointerFrame) -> Void)?
    var onHover: ((PointerFrame?) -> Void)?
    var onDown: ((String) -> Void)?
    var onUp: ((String) -> Void)?
    var onReset: (() -> Void)?
    var mode: PointerMode = .keyboard {
        didSet {
            clear(emit: false)
            refreshPencilHover()
            dragButton.isHidden = mode != .trackpad
            refreshAimButton()
            tabletSettings.isHidden = mode != .tablet
            areaOutline.isHidden = mode != .tablet
            setNeedsLayout()
        }
    }

    private let area = PointerTouchArea()
    private let dragButton = PointerButton(type: .system)
    private let aimButton = PointerButton(type: .system)
    private lazy var motionManager = CMMotionManager()
    private var gyroMotion = GyroCursorMotion()
    private var motionToken = 0
    private var aiming = false
    var gyroSensitivity = 1.0
    var gyroEnabled = false {
        didSet { if oldValue != gyroEnabled { refreshAimButton() } }
    }
    var connected = false {
        didSet {
            if oldValue != connected {
                refreshAimButton()
                refreshPencilHover()
            }
        }
    }
    static var canOfferPencilHover: Bool {
        if #available(iOS 16.1, *) { return UIDevice.current.userInterfaceIdiom == .pad }
        return false
    }
    var followsPencilHover = UserDefaults.standard.bool(forKey: "tablet.followPencilHover") {
        didSet {
            UserDefaults.standard.set(followsPencilHover, forKey: "tablet.followPencilHover")
            refreshPencilHover()
        }
    }

    private func refreshPencilHover() {
        area.setHoverEnabled(PencilHover.enabled(mode: mode, connected: connected,
                                                 optedIn: followsPencilHover, available: Self.canOfferPencilHover))
    }

    private let tabletSettings = UIButton(type: .system)
    private let areaOutline = UIView()
    private weak var tabletAreaEditor: TabletAreaEditor?
    private(set) var tabletArea: TabletArea = {
        let d = UserDefaults.standard
        func value(_ key: String, _ fallback: CGFloat) -> CGFloat {
            (d.object(forKey: "tabletArea." + key) as? NSNumber).map { CGFloat($0.doubleValue) } ?? fallback
        }
        return TabletArea(width: value("width", 1), height: value("height", 1),
                          horizontal: value("horizontal", 0.5), vertical: value("vertical", 0.5))
    }()
    var hasPressedButton: Bool { dragButton.pressed }

    func click(_ click: TrackpadClick) {
        guard !hasPressedButton else { return }
        onDown?(click.key)
        onUp?(click.key)
    }

    override init(frame: CGRect) {
        super.init(frame: frame)
        area.backgroundColor = UIColor(red: 0.12, green: 0.16, blue: 0.23, alpha: 1)
        area.layer.cornerRadius = 14
        area.layer.borderWidth = 1
        area.layer.borderColor = UIColor.white.withAlphaComponent(0.18).cgColor
        area.owner = self
        addSubview(area)
        areaOutline.isUserInteractionEnabled = false
        areaOutline.layer.cornerRadius = 12
        areaOutline.layer.borderWidth = 2
        areaOutline.layer.borderColor = UIColor.systemTeal.withAlphaComponent(0.72).cgColor
        areaOutline.backgroundColor = UIColor.systemTeal.withAlphaComponent(0.10)
        areaOutline.isHidden = true
        area.addSubview(areaOutline)
        tabletSettings.setTitle("Tablet Area", for: .normal)
        tabletSettings.titleLabel?.font = .preferredFont(forTextStyle: .headline)
        tabletSettings.backgroundColor = .secondarySystemBackground
        tabletSettings.layer.cornerRadius = 10
        tabletSettings.addTarget(self, action: #selector(configureTabletArea), for: .touchUpInside)
        tabletSettings.isHidden = true
        addSubview(tabletSettings)
        dragButton.setTitle("Hold to drag", for: .normal)
        dragButton.titleLabel?.font = .preferredFont(forTextStyle: .subheadline)
        dragButton.backgroundColor = .secondarySystemBackground
        dragButton.layer.cornerRadius = 12
        dragButton.accessibilityHint = "Hold while moving a second finger on the trackpad."
        dragButton.onChange = { [weak self] down in
            if down {
                self?.area.suppressTap()
                self?.onDown?("MouseL")
            } else {
                self?.onUp?("MouseL")
            }
        }
        dragButton.isHidden = true
        addSubview(dragButton)
        aimButton.setTitle("Hold to aim", for: .normal)
        aimButton.titleLabel?.font = .preferredFont(forTextStyle: .subheadline)
        aimButton.backgroundColor = .secondarySystemBackground
        aimButton.layer.cornerRadius = 12
        aimButton.accessibilityHint = "Hold while rotating the phone to move the cursor."
        aimButton.onChange = { [weak self] down in
            if down { self?.startAim() } else { self?.stopAim() }
        }
        aimButton.isHidden = true
        addSubview(aimButton)
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func layoutSubviews() {
        super.layoutSubviews()
        let footer = mode == .keyboard ? 0 : min(55, bounds.height * 0.35)
        let nextArea = CGRect(x: 0, y: 0, width: bounds.width, height: max(0, bounds.height - footer))
        if area.frame != nextArea {
            onHover?(nil)
            if area.isTracking || dragButton.pressed || aimButton.pressed { clear(emit: true) }
            tabletAreaEditor?.preview.setNeedsDisplay()
        }
        area.frame = nextArea
        areaOutline.frame = tabletArea.frame(in: area.bounds)
        let width = min(176, aimButton.isHidden ? bounds.width : max(0, (bounds.width - 8) / 2))
        let rect = CGRect(x: (bounds.width - width) / 2, y: max(0, bounds.height - footer + 6),
                          width: width, height: max(0, footer - 6))
        dragButton.frame = aimButton.isHidden ? rect : rect.offsetBy(dx: -(width + 8) / 2, dy: 0)
        aimButton.frame = rect.offsetBy(dx: (width + 8) / 2, dy: 0)
        tabletSettings.frame = rect
    }

    private func refreshAimButton() {
        let visible = mode == .trackpad && gyroEnabled
        aimButton.isHidden = !visible
        aimButton.isEnabled = visible && connected && motionManager.isDeviceMotionAvailable
        if visible {
            aimButton.setTitle(motionManager.isDeviceMotionAvailable ? "Hold to aim" : "Gyro unavailable", for: .normal)
        }
        if !aimButton.isEnabled { stopAim(); aimButton.clear() }
        setNeedsLayout()
    }

    private func startAim() {
        guard !aiming, gyroEnabled, connected, mode == .trackpad, motionManager.isDeviceMotionAvailable else { return }
        aiming = true
        motionToken &+= 1
        let token = motionToken
        gyroMotion = GyroCursorMotion()
        motionManager.deviceMotionUpdateInterval = 1 / 60
        motionManager.startDeviceMotionUpdates(using: .xArbitraryZVertical, to: .main) { [weak self] data, error in
            guard let self, self.aiming, token == self.motionToken,
                  self.connected, self.mode == .trackpad, self.aimButton.pressed else { return }
            guard error == nil, let data else { self.stopAim(); self.aimButton.clear(); return }
            let orientation = self.window?.windowScene?.interfaceOrientation
            guard orientation == .landscapeLeft || orientation == .landscapeRight else {
                self.gyroMotion = GyroCursorMotion()
                return
            }
            let r = data.rotationRate
            let g = data.gravity
            if let frame = self.gyroMotion.update(time: data.timestamp,
                rotation: SIMD3(r.x, r.y, r.z), gravity: SIMD3(g.x, g.y, g.z),
                screenRight: orientation == .landscapeLeft ? -1 : 1, sensitivity: self.gyroSensitivity) {
                self.onFrame?(frame)
            }
        }
    }

    private func stopAim() {
        guard aiming else { return }
        aiming = false
        motionToken &+= 1
        motionManager.stopDeviceMotionUpdates()
        gyroMotion = GyroCursorMotion()
    }

    @objc private func configureTabletArea() {
        var responder: UIResponder? = self
        while let candidate = responder, !(candidate is UIViewController) { responder = candidate.next }
        guard let controller = responder as? UIViewController, controller.presentedViewController == nil else { return }
        clear(emit: true)
        let editor = TabletAreaEditor(area: tabletArea, canvas: area)
        tabletAreaEditor = editor
        editor.onChange = { [weak self] value in
            guard let self else { return }
            self.tabletArea = value
            let d = UserDefaults.standard
            d.set(Double(value.width), forKey: "tabletArea.width")
            d.set(Double(value.height), forKey: "tabletArea.height")
            d.set(Double(value.horizontal), forKey: "tabletArea.horizontal")
            d.set(Double(value.vertical), forKey: "tabletArea.vertical")
            self.setNeedsLayout()
        }
        controller.present(UINavigationController(rootViewController: editor), animated: true)
    }

    func clear(emit: Bool) {
        area.clear()
        dragButton.clear()
        stopAim()
        aimButton.clear()
        if emit { onReset?() }
    }
}

private final class PointerTouchArea: UIView {
    weak var owner: PointerSurface?
    private var contacts: [UITouch: CGPoint] = [:]
    private var motion = TrackpadMotion<UITouch>()
    private var tap = TrackpadTap<UITouch>()
    private var pen: UITouch?
    private var hover: UIHoverGestureRecognizer?
    var isTracking: Bool { !contacts.isEmpty || pen != nil }

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isExclusiveTouch = false
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func suppressTap() { tap.cancelClick() }

    func setHoverEnabled(_ enabled: Bool) {
        if !enabled {
            if let hover { removeGestureRecognizer(hover) }
            hover = nil
            owner?.onHover?(nil)
        } else if hover == nil {
            let gesture = UIHoverGestureRecognizer(target: self, action: #selector(pencilHovered(_:)))
            gesture.allowedTouchTypes = [UITouch.TouchType.pencil.rawValue as NSNumber]
            gesture.cancelsTouchesInView = false
            gesture.delaysTouchesBegan = false
            gesture.delaysTouchesEnded = false
            hover = gesture
            addGestureRecognizer(gesture)
        }
    }

    @objc private func pencilHovered(_ gesture: UIHoverGestureRecognizer) {
        guard gesture === hover, let owner else { return }
        guard gesture.state == .began || gesture.state == .changed else {
            owner.onHover?(nil)
            return
        }
        owner.onHover?(PencilHover.position(gesture.location(in: self),
                                            in: owner.tabletArea.frame(in: bounds), touching: pen != nil))
    }

    func clear() {
        owner?.onHover?(nil)
        contacts.removeAll(keepingCapacity: true)
        motion.reset()
        tap.reset()
        pen = nil
    }

    private func sendPosition(_ point: CGPoint) {
        guard let owner else { return }
        if let frame = PointerFrame.tabletPosition(point, in: owner.tabletArea.frame(in: bounds)) { owner.onFrame?(frame) }
    }

    private func sendMotion() {
        if let frame = motion.update(contacts) { owner?.onFrame?(frame) }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        switch owner?.mode {
        case .tablet:
            guard let owner, pen == nil, bounds.width > 0, bounds.height > 0 else { return }
            owner.onHover?(nil)
            let active = owner.tabletArea.frame(in: bounds)
            guard let first = touches.filter({ active.contains($0.location(in: self)) })
                .min(by: { $0.timestamp < $1.timestamp }) else { return }
            pen = first
            sendPosition(first.location(in: self))
            if pen === first { owner.onDown?("MouseL") }
        case .trackpad:
            for touch in touches.sorted(by: { $0.timestamp < $1.timestamp }) {
                let point = touch.location(in: self)
                contacts[touch] = point
                tap.begin(touch, at: point, time: touch.timestamp, blocked: owner?.hasPressedButton == true)
            }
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
            for touch in touches where contacts[touch] != nil {
                for sample in event?.coalescedTouches(for: touch) ?? [] {
                    tap.move(touch, to: sample.location(in: self), blocked: owner?.hasPressedButton == true)
                }
                let point = touch.location(in: self)
                contacts[touch] = point
                tap.move(touch, to: point, blocked: owner?.hasPressedButton == true)
            }
            if !tap.couldClick { sendMotion() }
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
            for touch in touches.sorted(by: { $0.timestamp < $1.timestamp }) {
                guard contacts.removeValue(forKey: touch) != nil else { continue }
                if let click = tap.end(touch, at: touch.location(in: self), time: touch.timestamp,
                                       blocked: owner?.hasPressedButton == true) {
                    owner?.click(click)
                }
            }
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

private final class TabletAreaPreview: UIView {
    private weak var canvas: UIView?
    var area = TabletArea() {
        didSet { setNeedsDisplay() }
    }

    init(canvas: UIView) {
        self.canvas = canvas
        super.init(frame: .zero)
        isOpaque = false
        isUserInteractionEnabled = false
        accessibilityElementsHidden = true
        contentMode = .redraw
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func draw(_ rect: CGRect) {
        guard let size = canvas?.bounds.size, size.width > 0, size.height > 0,
              let context = UIGraphicsGetCurrentContext() else { return }
        let scale = min(min(bounds.width, 216) / size.width, bounds.height / size.height)
        let width = size.width * scale
        let height = size.height * scale
        let outline = CGRect(x: bounds.midX - width / 2, y: bounds.midY - height / 2,
                             width: width, height: height)
        let active = area.frame(in: outline)

        context.clip(to: outline)
        context.setStrokeColor(UIColor.secondaryLabel.cgColor)
        context.stroke(outline, width: 2)
        context.setFillColor(UIColor.systemTeal.withAlphaComponent(0.16).cgColor)
        context.fill(active)
        context.setStrokeColor(UIColor.systemTeal.cgColor)
        context.stroke(active, width: 2)
    }
}

private final class TabletAreaEditor: UIViewController {
    var onChange: ((TabletArea) -> Void)?
    let preview: TabletAreaPreview
    private var area: TabletArea
    private var controls: [UISlider] = []

    init(area: TabletArea, canvas: UIView) {
        self.area = area
        preview = TabletAreaPreview(canvas: canvas)
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Tablet Area"
        view.backgroundColor = .systemBackground
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(done))
        navigationItem.leftBarButtonItem = UIBarButtonItem(title: "Reset", style: .plain, target: self, action: #selector(reset))
        let scroll = UIScrollView()
        scroll.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scroll)
        let fields = UIStackView()
        fields.translatesAutoresizingMaskIntoConstraints = false
        fields.axis = .vertical
        fields.spacing = 12
        scroll.addSubview(fields)
        let guide = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: guide.topAnchor), scroll.bottomAnchor.constraint(equalTo: guide.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: guide.leadingAnchor), scroll.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            fields.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor, constant: 10),
            fields.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -14),
            fields.leadingAnchor.constraint(equalTo: scroll.contentLayoutGuide.leadingAnchor, constant: 20),
            fields.trailingAnchor.constraint(equalTo: scroll.contentLayoutGuide.trailingAnchor, constant: -20),
            fields.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -40)
        ])
        fields.addArrangedSubview(preview)
        preview.heightAnchor.constraint(equalToConstant: 64).isActive = true
        let help = UILabel()
        help.text = "Teal shows the active area. Position is a percentage of the space left over in that direction. Full width or height disables its position slider."
        help.font = .preferredFont(forTextStyle: .footnote)
        help.textColor = .secondaryLabel
        help.numberOfLines = 0
        help.adjustsFontForContentSizeCategory = true
        fields.addArrangedSubview(help)

        for (index, name) in ["Width", "Height", "Horizontal position", "Vertical position"].enumerated() {
            let label = UILabel()
            label.text = name
            label.font = .preferredFont(forTextStyle: .body)
            label.numberOfLines = 0
            label.adjustsFontForContentSizeCategory = true
            label.isAccessibilityElement = false
            label.setContentHuggingPriority(.required, for: .horizontal)
            let control = UISlider()
            control.minimumValue = index < 2 ? 0.15 : 0
            control.maximumValue = 1
            control.accessibilityLabel = name
            control.addTarget(self, action: #selector(changed), for: .valueChanged)
            controls.append(control)
            let row = UIStackView(arrangedSubviews: [label, control])
            row.alignment = .center
            row.spacing = 12
            NSLayoutConstraint.activate([
                control.heightAnchor.constraint(greaterThanOrEqualToConstant: 44),
                control.widthAnchor.constraint(greaterThanOrEqualTo: row.widthAnchor, multiplier: 0.45)
            ])
            fields.addArrangedSubview(row)
        }
        sync()
    }

    private func sync() {
        for (control, value) in zip(controls, [area.width, area.height, area.horizontal, area.vertical]) {
            control.value = Float(value)
            control.accessibilityValue = control.value.formatted(.percent.precision(.fractionLength(0)))
        }
        controls[2].isEnabled = area.width < 0.999
        controls[3].isEnabled = area.height < 0.999
        preview.area = area
    }

    @objc private func changed() {
        area = TabletArea(width: CGFloat(controls[0].value), height: CGFloat(controls[1].value),
                          horizontal: CGFloat(controls[2].value), vertical: CGFloat(controls[3].value))
        sync()
        onChange?(area)
    }

    @objc private func reset() {
        area = TabletArea()
        sync()
        onChange?(area)
    }

    @objc private func done() { dismiss(animated: true) }
}
