import UIKit

final class ControllerViewController: UIViewController {
    private let transport = ControllerTransport()
    private let surface = PadSurface()
    private let pointer = PointerSurface(frame: .zero)
    private let orbit = OrbitSurface(frame: .zero)
    private let air = AirBar(frame: .zero)
    private let midi = MIDISurface(frame: .zero)
    private let gamepad = GamepadSurface(frame: .zero)
    private let connectionButton = UIButton(type: .system)
    private let codeButton = UIButton(type: .system)
    private let picker = UIButton(type: .system)
    private let editKeys = UIButton(type: .system)
    private let settings = UIButton(type: .system)
    private var selectedLayout = ControllerLayout.rhythm(.four)
    private let slideButton = UIButton(type: .system)
    private let showHeader = UIButton(type: .system)
    private var headerGlass: UIVisualEffectView!
    private var surfaceExpandedTop: NSLayoutConstraint!
    private var surfaceCollapsedTop: NSLayoutConstraint!
    private var isHeaderCollapsed = false
    private var wasConnected = false

    private enum HapticLevel: String, CaseIterable {
        case light = "Light", medium = "Medium", firm = "Firm"

        var style: UIImpactFeedbackGenerator.FeedbackStyle {
            switch self {
            case .light: return .light
            case .medium: return .medium
            case .firm: return .heavy
            }
        }
    }

    private var hapticGenerator: UIImpactFeedbackGenerator?
    private var hapticGeneration = 0
    private var hapticPending = false
    private var didEnableHaptics = false
    private var isForeground = false
    private var isConnectionPaused = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        view.tintColor = .systemMint
        overrideUserInterfaceStyle = .dark

        var connectionStyle = UIButton.Configuration.plain()
        connectionStyle.image = UIImage(systemName: "chevron.down", withConfiguration: UIImage.SymbolConfiguration(pointSize: 10, weight: .semibold))
        connectionStyle.imagePlacement = .trailing
        connectionStyle.imagePadding = 4
        connectionStyle.titleLineBreakMode = .byTruncatingTail
        connectionStyle.contentInsets = NSDirectionalEdgeInsets(top: 0, leading: 4, bottom: 0, trailing: 4)
        connectionButton.configuration = connectionStyle
        connectionButton.contentHorizontalAlignment = .leading
        connectionButton.showsMenuAsPrimaryAction = true
        connectionButton.accessibilityLabel = "USB connection"
        connectionButton.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        connectionButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true
        updateConnectionMenu()

        var pairStyle = UIButton.Configuration.plain()
        pairStyle.image = UIImage(systemName: "doc.on.doc")
        pairStyle.imagePadding = 5
        pairStyle.contentInsets = NSDirectionalEdgeInsets(top: 0, leading: 4, bottom: 0, trailing: 4)
        codeButton.configuration = pairStyle
        codeButton.setTitle("Pair " + transport.code, for: .normal)
        codeButton.titleLabel?.font = .monospacedDigitSystemFont(ofSize: 16, weight: .semibold)
        codeButton.accessibilityLabel = "Copy pairing code " + transport.code.map(String.init).joined(separator: " ")
        codeButton.accessibilityHint = "Copies the code to the clipboard"
        codeButton.addTarget(self, action: #selector(copyPairingCode), for: .touchUpInside)
        codeButton.setContentCompressionResistancePriority(.required, for: .horizontal)
        codeButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true

        picker.configuration = .tinted()
        picker.accessibilityLabel = "Layout"
        picker.configuration?.image = UIImage(systemName: "chevron.down", withConfiguration: UIImage.SymbolConfiguration(pointSize: 11, weight: .semibold))
        picker.configuration?.imagePlacement = .trailing
        picker.configuration?.imagePadding = 6
        picker.addTarget(self, action: #selector(showLayouts), for: .touchUpInside)
        picker.setContentCompressionResistancePriority(.required, for: .horizontal)
        picker.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true

        settings.configuration = .plain()
        settings.configuration?.image = UIImage(systemName: "slider.horizontal.3")
        settings.showsMenuAsPrimaryAction = true
        settings.widthAnchor.constraint(equalToConstant: 44).isActive = true
        settings.heightAnchor.constraint(equalToConstant: 44).isActive = true

        editKeys.configuration = .gray()
        editKeys.configuration?.title = "Edit bindings"
        editKeys.addTarget(self, action: #selector(editCurrentBindings), for: .touchUpInside)
        editKeys.setContentCompressionResistancePriority(.required, for: .horizontal)
        editKeys.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true

        slideButton.configuration = .gray()
        slideButton.addTarget(self, action: #selector(toggleSliding), for: .touchUpInside)
        slideButton.accessibilityLabel = "Slide across pads"
        slideButton.setContentCompressionResistancePriority(.required, for: .horizontal)
        slideButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true

        let divider = UIView()
        divider.backgroundColor = .separator
        divider.widthAnchor.constraint(equalToConstant: 1).isActive = true
        divider.heightAnchor.constraint(equalToConstant: 24).isActive = true
        let playControls = UIStackView(arrangedSubviews: [picker, settings, editKeys, slideButton])
        playControls.spacing = 4
        playControls.alignment = .center
        let hideHeader = UIButton(type: .system)
        setupHeaderHandle(hideHeader, symbol: "chevron.left", title: "Hide top bar", action: #selector(collapseHeader))
        let header = UIStackView(arrangedSubviews: [connectionButton, codeButton, divider, playControls, hideHeader])
        header.axis = .horizontal
        header.spacing = 8
        header.alignment = .center

        headerGlass = makeHeaderGlass()
        let hideSwipe = UISwipeGestureRecognizer(target: self, action: #selector(collapseHeader))
        hideSwipe.direction = .left
        headerGlass.contentView.addGestureRecognizer(hideSwipe)
        setupHeaderHandle(showHeader, symbol: "chevron.right", title: "Show top bar", action: #selector(expandHeader))
        showHeader.configuration?.title = "Show controls"
        let showSwipe = UISwipeGestureRecognizer(target: self, action: #selector(expandHeader))
        showSwipe.direction = .right
        showHeader.addGestureRecognizer(showSwipe)
        showHeader.translatesAutoresizingMaskIntoConstraints = false
        showHeader.alpha = 0
        showHeader.isHidden = true
        headerGlass.translatesAutoresizingMaskIntoConstraints = false
        header.translatesAutoresizingMaskIntoConstraints = false
        surface.translatesAutoresizingMaskIntoConstraints = false
        headerGlass.contentView.addSubview(header)
        view.addSubview(headerGlass)
        view.addSubview(surface)
        pointer.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(pointer)
        gamepad.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(gamepad)
        midi.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(midi)
        air.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(air)
        orbit.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(orbit)
        view.addSubview(showHeader)

        let safe = view.safeAreaLayoutGuide
        surfaceExpandedTop = surface.topAnchor.constraint(equalTo: headerGlass.bottomAnchor, constant: 8)
        surfaceCollapsedTop = surface.topAnchor.constraint(equalTo: showHeader.bottomAnchor, constant: 4)
        NSLayoutConstraint.activate([
            hideHeader.widthAnchor.constraint(equalToConstant: 44),
            hideHeader.heightAnchor.constraint(equalToConstant: 44),
            showHeader.topAnchor.constraint(equalTo: safe.topAnchor, constant: 2),
            showHeader.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 6),
            showHeader.widthAnchor.constraint(greaterThanOrEqualToConstant: 132),
            showHeader.heightAnchor.constraint(equalToConstant: 44),
            headerGlass.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 6),
            headerGlass.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -6),
            headerGlass.topAnchor.constraint(equalTo: safe.topAnchor, constant: 3),
            header.leadingAnchor.constraint(equalTo: headerGlass.contentView.leadingAnchor, constant: 10),
            header.trailingAnchor.constraint(equalTo: headerGlass.contentView.trailingAnchor, constant: -8),
            header.topAnchor.constraint(equalTo: headerGlass.contentView.topAnchor, constant: 7),
            header.bottomAnchor.constraint(equalTo: headerGlass.contentView.bottomAnchor, constant: -7),
            surface.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 4),
            surface.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -4),
            surfaceExpandedTop,
            surface.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -4),
            pointer.leadingAnchor.constraint(equalTo: surface.leadingAnchor),
            pointer.trailingAnchor.constraint(equalTo: surface.trailingAnchor),
            pointer.topAnchor.constraint(equalTo: surface.topAnchor),
            pointer.bottomAnchor.constraint(equalTo: surface.bottomAnchor),
            orbit.leadingAnchor.constraint(equalTo: surface.leadingAnchor),
            orbit.trailingAnchor.constraint(equalTo: surface.trailingAnchor),
            orbit.topAnchor.constraint(equalTo: surface.topAnchor),
            orbit.bottomAnchor.constraint(equalTo: surface.bottomAnchor),
            air.leadingAnchor.constraint(equalTo: surface.leadingAnchor),
            air.trailingAnchor.constraint(equalTo: surface.trailingAnchor),
            air.topAnchor.constraint(equalTo: surface.topAnchor),
            air.bottomAnchor.constraint(equalTo: surface.bottomAnchor),
            midi.leadingAnchor.constraint(equalTo: surface.leadingAnchor),
            midi.trailingAnchor.constraint(equalTo: surface.trailingAnchor),
            midi.topAnchor.constraint(equalTo: surface.topAnchor),
            midi.bottomAnchor.constraint(equalTo: surface.bottomAnchor),
            gamepad.leadingAnchor.constraint(equalTo: surface.leadingAnchor),
            gamepad.trailingAnchor.constraint(equalTo: surface.trailingAnchor),
            gamepad.topAnchor.constraint(equalTo: surface.topAnchor),
            gamepad.bottomAnchor.constraint(equalTo: surface.bottomAnchor)
        ])

        surface.onController = { [weak self] frame in self?.transport.gamepadFrame(frame) }
        orbit.onFrame = { [weak self] frame in self?.transport.orbitFrame(frame) }
        orbit.onTap = { [weak self] in self?.requestTapFeedback() }
        air.onSlider = { [weak self] state in self?.transport.slider(state) }
        air.onTap = { [weak self] in self?.requestTapFeedback() }
        air.onKey = { [weak self] key, down in
            if down { self?.transport.down(key) } else { self?.transport.up(key) }
        }
        surface.onTap = { [weak self] in self?.requestTapFeedback() }
        surface.onDown = { [weak self] key in self?.transport.down(key) }
        surface.onUp = { [weak self] key in self?.transport.up(key) }
        surface.onReset = { [weak self] in
            self?.transport.releaseAll()
            self?.invalidateTapFeedback()
        }
        pointer.onDown = { [weak self] key in
            self?.transport.down(key)
            self?.requestTapFeedback()
        }
        pointer.onUp = { [weak self] key in self?.transport.up(key) }
        pointer.onReset = { [weak self] in
            self?.transport.releaseAll()
            self?.invalidateTapFeedback()
        }
        pointer.onFrame = { [weak self] frame in self?.transport.pointerFrame(frame) }
        pointer.onHover = { [weak self] frame in
            guard let self else { return }
            let active = self.isForeground && self.presentedViewController == nil
            self.transport.pencilHover(active ? frame : nil)
        }
        gamepad.onFrame = { [weak self] frame in self?.transport.gamepadFrame(frame) }
        gamepad.onTap = { [weak self] in self?.requestTapFeedback() }
        midi.onNote = { [weak self] instrument, note, down in
            self?.transport.midiNote(instrument, note: note, down: down)
        }
        midi.onTap = { [weak self] in self?.requestTapFeedback() }
        midi.onReset = { [weak self] in self?.transport.releaseAll() }
        transport.onStatus = { [weak self] message, connected in
            guard let self else { return }
            self.pointer.connected = connected
            self.gamepad.connected = connected && self.selectedLayout == .gamepad
            self.updateConnectionMenu(message, connected: connected)
            if connected != self.wasConnected {
                self.wasConnected = connected
                // Do not carry pads pressed before pairing across the handshake.
                self.orbit.clear(emit: false)
                self.air.clear(emit: false)
                self.midi.clear()
                self.surface.clear(emit: false)
                self.pointer.clear(emit: false)
            }
        }

        pointer.gyroEnabled = UserDefaults.standard.bool(forKey: "gyroAimEnabled")
        let sensitivity = UserDefaults.standard.double(forKey: "gyroAimSensitivity")
        pointer.gyroSensitivity = sensitivity > 0 ? sensitivity : 1
        applyLayout(.rhythm(.four))
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        let title = view.safeAreaLayoutGuide.layoutFrame.width < 700 ? "Edit keys" : "Edit bindings"
        if editKeys.configuration?.title != title { editKeys.configuration?.title = title }
    }

    private func setupHeaderHandle(_ button: UIButton, symbol: String, title: String, action: Selector) {
        var configuration = UIButton.Configuration.tinted()
        configuration.image = UIImage(systemName: symbol, withConfiguration: UIImage.SymbolConfiguration(pointSize: 13, weight: .semibold))
        configuration.cornerStyle = .capsule
        configuration.baseForegroundColor = view.tintColor
        configuration.contentInsets = .zero
        button.configuration = configuration
        button.accessibilityLabel = title
        button.addTarget(self, action: action, for: .touchUpInside)
    }

    @objc private func copyPairingCode() {
        UIPasteboard.general.string = transport.code
        UIAccessibility.post(notification: .announcement, argument: "Pairing code copied")
    }

    private func updateConnectionMenu(_ message: String = "USB listener paused", connected: Bool = false) {
        let paused = message == "USB listener paused"
        let failed = message == "USB listener unavailable. Reopen the app."
        let detail = failed ? "USB listener unavailable" : message
        let canStart = paused || failed
        let title: String
        switch message {
        case _ where connected: title = "Connected"
        case _ where paused: title = "Paused"
        case _ where failed: title = "USB Error"
        case "Starting USB listener…": title = "Starting…"
        case "Checking pairing code…": title = "Pairing…"
        case "Check pairing code and desktop mode": title = "Check Code"
        default: title = "Waiting"
        }
        connectionButton.configuration?.title = title
        connectionButton.configuration?.baseForegroundColor = failed ? .systemRed :
            connected ? view.tintColor : .secondaryLabel
        connectionButton.accessibilityValue = detail

        var actions: [UIMenuElement] = []
        if canStart {
            actions.append(UIAction(title: failed ? "Retry" : "Connect", image: UIImage(systemName: "arrow.clockwise")) { [weak self] _ in
                guard let self, self.isForeground else { return }
                self.isConnectionPaused = false
                self.transport.start()
            })
        }
        actions.append(UIAction(title: canStart || connected ? "USB Setup…" : "Connect Desktop…",
                                image: UIImage(systemName: "questionmark.circle")) { [weak self] _ in
            self?.showUSBSetup()
        })
        actions.append(UIAction(title: "Copy Pairing Code", image: UIImage(systemName: "doc.on.doc")) { [weak self] _ in
            self?.copyPairingCode()
        })
        if !canStart {
            actions.append(UIAction(title: "Disconnect", attributes: .destructive) { [weak self] _ in
                guard let self else { return }
                self.isConnectionPaused = true
                self.stopInput()
            })
        }
        connectionButton.menu = UIMenu(title: detail, children: actions)
    }

    private func showUSBSetup() {
        let desktop: String
        switch transport.mode {
        case .keyboard:
            desktop = "In the desktop app, choose Keyboard, enter the code, then choose Test Input or Enable. The app uses iproxy for USB forwarding."
        case .trackpad, .tablet:
            let mode = transport.mode == .trackpad ? "Trackpad" : "Tablet"
            let systems = transport.mode == .trackpad ? "Mac, Windows or Linux" : "Mac or Windows"
            desktop = "In OpenMobileController on \(systems), choose \(mode), enter the code, then click Test Input. For live input, click Stop, re-enter the code, then click Enable \(mode). The app uses iproxy for USB forwarding."
        case .orbit:
            desktop = "On Windows choose Orbit. Set Display Area to the playfield, enter the code and choose Enable Orbit."
        case .slider:
            desktop = "On Windows choose Air Bar and enter the code. Enable Air Bar sends slider and air input to a compatible Brokenithm reader."
        case .midi:
            desktop = "Choose MIDI on Mac or Windows and enter the code. On Windows, select your MIDI output. Click Enable MIDI, then enable the same input in FL Studio. On Mac the input is OpenMobileController MIDI."
        case .gamepad:
            desktop = """
            Choose Gamepad in the desktop app and enter the code. Click Enable Gamepad to play. Windows needs vJoy device 1. Linux needs /dev/uinput access. Mac supports preview only.
            """
        }
        let message = "Unlock your device, plug it in by USB, and tap Trust if asked.\n\n\(desktop)\n\nPairing code: \(transport.code)"
        let alert = UIAlertController(title: "Connect Desktop", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Copy Pairing Code", style: .default) { [weak self] _ in
            self?.copyPairingCode()
        })
        alert.addAction(UIAlertAction(title: "Done", style: .cancel))
        present(alert, animated: true)
    }

    @objc private func collapseHeader() { setHeaderCollapsed(true) }
    @objc private func expandHeader() { setHeaderCollapsed(false) }

    private func releaseSurfaceInput() {
        orbit.clear(emit: false)
        air.clear(emit: false)
        surface.clear(emit: transport.mode == .gamepad)
        pointer.clear(emit: false)
        midi.clear()
        gamepad.clear(emit: true)
        transport.releaseAll()
        invalidateTapFeedback()
    }

    private func setHeaderCollapsed(_ collapsed: Bool) {
        guard collapsed != isHeaderCollapsed else { return }
        isHeaderCollapsed = collapsed
        releaseSurfaceInput()
        view.layoutIfNeeded()
        if collapsed {
            surfaceExpandedTop.isActive = false
            surfaceCollapsedTop.isActive = true
        } else {
            surfaceCollapsedTop.isActive = false
            surfaceExpandedTop.isActive = true
        }
        headerGlass.isUserInteractionEnabled = !collapsed
        showHeader.isUserInteractionEnabled = collapsed
        if collapsed { showHeader.isHidden = false } else { headerGlass.isHidden = false }
        let reduce = UIAccessibility.isReduceMotionEnabled
        UIView.animate(withDuration: reduce ? 0 : 0.23, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction, .curveEaseInOut]) {
            self.headerGlass.alpha = collapsed ? 0 : 1
            self.headerGlass.transform = collapsed && !reduce ? CGAffineTransform(translationX: -38, y: 0) : .identity
            self.showHeader.alpha = collapsed ? 1 : 0
            self.view.layoutIfNeeded()
        } completion: { [weak self] _ in
            guard let self, collapsed == self.isHeaderCollapsed else { return }
            self.headerGlass.isHidden = collapsed
            self.showHeader.isHidden = !collapsed
            UIAccessibility.post(notification: .layoutChanged, argument: collapsed ? self.showHeader : self.picker)
        }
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
        isForeground = true
        if !isConnectionPaused { transport.start() }
    }

    func suspendInput() {
        guard isViewLoaded else { return }
        isForeground = false
        stopInput()
    }

    private func stopInput() {
        invalidateTapFeedback()
        transport.stop()
        orbit.clear(emit: false)
        air.clear(emit: false)
        surface.clear(emit: false)
        pointer.clear(emit: false)
        midi.clear()
        gamepad.clear(emit: false)
    }

    @objc private func showLayouts() {
        guard presentedViewController == nil else { return }
        releaseSurfaceInput()
        let menu = LayoutPicker(from: picker, current: selectedLayout) { [weak self] layout in
            self?.applyLayout(layout)
        }
        present(menu, animated: true)
    }

    private func updateLayoutMenu() {
        didEnableHaptics = hapticsEnabled
        picker.configuration?.title = selectedLayout.name
        picker.accessibilityValue = selectedLayout.name
        settings.accessibilityLabel = selectedLayout.name + " settings"
        editKeys.isHidden = selectedLayout.rhythmLayout.map(controllerOutput) ?? true
        var actions: [UIMenuElement] = []
        if let layout = selectedLayout.rhythmLayout, layout.hasController || layout == .air {
            let enabled = controllerOutput(layout)
            let options = ["Keyboard", layout == .air ? "Slider I/O" : "Controller"].enumerated().map { index, name in
                UIAction(title: name, state: enabled == (index == 1) ? .on : .off) { [weak self] _ in
                    guard let self else { return }
                    UserDefaults.standard.set(index == 1, forKey: layout.outputPreference)
                    self.applyLayout(self.selectedLayout)
                }
            }
            actions.append(UIMenu(title: "Output: " + options[enabled ? 1 : 0].title, children: options))
        }
        if selectedLayout == .tablet, PointerSurface.canOfferPencilHover {
            let enabled = pointer.followsPencilHover
            let toggle = UIAction(title: "Follow Pencil hover", state: enabled ? .on : .off) { [weak self] _ in
                self?.pointer.followsPencilHover = !enabled
                self?.updateLayoutMenu()
            }
            toggle.subtitle = "Move without pressing on iPads that support Apple Pencil hover."
            actions.append(toggle)
        }
        if selectedLayout == .trackpad {
            let enabled = pointer.gyroEnabled
            let toggle = UIAction(title: "Enabled", state: enabled ? .on : .off) { [weak self] _ in
                UserDefaults.standard.set(!enabled, forKey: "gyroAimEnabled")
                self?.pointer.gyroEnabled = !enabled
                self?.updateLayoutMenu()
            }
            let levels = [("Low", 0.65), ("Normal", 1.0), ("High", 1.5)].map { title, value in
                UIAction(title: title, state: pointer.gyroSensitivity == value ? .on : .off) { [weak self] _ in
                    UserDefaults.standard.set(value, forKey: "gyroAimSensitivity")
                    self?.pointer.gyroSensitivity = value
                    self?.updateLayoutMenu()
                }
            }
            actions.append(UIMenu(title: enabled ? "Gyro Aim: On" : "Gyro Aim: Off", children: [toggle] + levels))
        }
        if selectedLayout == .rhythm(.iidx) {
            let right = UserDefaults.standard.bool(forKey: "iidxScratchRight")
            actions += [UIAction(title: right ? "Turntable: Move Left" : "Turntable: Move Right") { [weak self] _ in
                UserDefaults.standard.set(!right, forKey: "iidxScratchRight")
                self?.applyLayout(.rhythm(.iidx))
            }]
        }
        if selectedLayout == .rhythm(.sdvx) {
            let analog = controllerOutput(.sdvx)
            let modeKey = analog ? "sdvxAnalogTurn" : "sdvxLaserLever"
            let lever = UserDefaults.standard.bool(forKey: modeKey)
            let modes = ["Swipe", analog ? "Turn" : "Lever"].enumerated().map { index, name in
                UIAction(title: name, state: (index == 1) == lever ? .on : .off) { [weak self] _ in
                    UserDefaults.standard.set(index == 1, forKey: modeKey)
                    self?.applyLayout(.rhythm(.sdvx))
                }
            }
            let current = laserSensitivity
            let speeds = [("Low", 0.65), ("Normal", 1.0), ("High", 1.55)].map { name, value in
                UIAction(title: name, state: current == CGFloat(value) ? .on : .off) { [weak self] _ in
                    UserDefaults.standard.set(value, forKey: "sdvxLaserSensitivity")
                    self?.applyLayout(.rhythm(.sdvx))
                }
            }
            actions += [
                UIMenu(title: "Laser mode", children: modes),
                UIMenu(title: "Laser sensitivity", children: speeds)
            ]
        }
        actions.append(makeHapticMenu())
        settings.menu = UIMenu(title: selectedLayout.name, children: actions)
    }

    private var hapticPrefix: String { "tapHaptics." + selectedLayout.name }
    private var hapticsEnabled: Bool { UserDefaults.standard.bool(forKey: hapticPrefix + ".enabled") }
    private var hapticLevel: HapticLevel {
        UserDefaults.standard.string(forKey: hapticPrefix + ".level").flatMap(HapticLevel.init(rawValue:)) ?? .medium
    }

    private func makeHapticMenu() -> UIMenu {
        let enabled = hapticsEnabled
        let current = hapticLevel
        let prefix = hapticPrefix
        let toggle = UIAction(title: "Enabled", state: enabled ? .on : .off) { [weak self] _ in
            UserDefaults.standard.set(!enabled, forKey: prefix + ".enabled")
            self?.invalidateTapFeedback()
            self?.updateLayoutMenu()
        }
        let levels = HapticLevel.allCases.map { level in
            UIAction(title: level.rawValue, state: level == current ? .on : .off) { [weak self] _ in
                UserDefaults.standard.set(level.rawValue, forKey: prefix + ".level")
                self?.invalidateTapFeedback()
                self?.updateLayoutMenu()
            }
        }
        return UIMenu(title: enabled ? "Tap haptics: " + current.rawValue : "Tap haptics: Off",
                      children: [toggle, UIMenu(title: "Intensity", options: .displayInline, children: levels)])
    }

    private func invalidateTapFeedback() {
        hapticGeneration &+= 1
        hapticPending = false
        hapticGenerator = nil
    }

    private func requestTapFeedback() {
        guard isForeground, didEnableHaptics, !hapticPending else { return }
        hapticPending = true
        let generation = hapticGeneration
        // Send input synchronously; schedule at most one impact per input batch.
        DispatchQueue.main.async { [weak self] in
            guard let self, generation == self.hapticGeneration else { return }
            self.hapticPending = false
            guard self.isForeground, self.didEnableHaptics else { return }
            if self.hapticGenerator == nil {
                self.hapticGenerator = UIImpactFeedbackGenerator(style: self.hapticLevel.style)
            }
            self.hapticGenerator?.impactOccurred()
        }
    }

    private var laserSensitivity: CGFloat {
        let value = UserDefaults.standard.double(forKey: "sdvxLaserSensitivity")
        return value > 0 ? CGFloat(value) : 1
    }

    private func setSliding(_ enabled: Bool) {
        surface.sliding = enabled
        slideButton.setTitle(enabled ? "Slide: On" : "Slide: Off", for: .normal)
        slideButton.accessibilityValue = enabled ? "On" : "Off"
    }

    @objc private func toggleSliding() {
        guard let key = selectedLayout.slidePreferenceKey else { return }
        let enabled = !surface.sliding
        UserDefaults.standard.set(enabled, forKey: key)
        setSliding(enabled)
    }

    private func controllerOutput(_ layout: RhythmLayout) -> Bool {
        (layout.hasController || layout == .air) && UserDefaults.standard.bool(forKey: layout.outputPreference)
    }

    private func bindings(_ layout: RhythmLayout) -> RhythmBindings {
        RhythmBindings(layout, saved: UserDefaults.standard.stringArray(forKey: layout.bindingPreference))
    }

    @objc private func editCurrentBindings() {
        guard let layout = selectedLayout.rhythmLayout, !controllerOutput(layout),
              presentedViewController == nil else { return }
        surface.clear(emit: true)
        air.clear(emit: true)
        let editor = BindingEditor(bindings(layout)) { [weak self] edited in
            guard let self else { return }
            UserDefaults.standard.set(edited.keys, forKey: layout.bindingPreference)
            self.applyLayout(self.selectedLayout)
        }
        let navigation = UINavigationController(rootViewController: editor)
        navigation.modalPresentationStyle = .formSheet
        navigation.overrideUserInterfaceStyle = .dark
        navigation.view.tintColor = view.tintColor
        present(navigation, animated: true)
    }

    private func applyLayout(_ layout: ControllerLayout) {
        if selectedLayout != layout { invalidateTapFeedback() }
        selectedLayout = layout
        updateLayoutMenu()
        let rhythm = layout.rhythmLayout
        let controller = rhythm.map(controllerOutput) ?? false
        let mode = layout.mode(controller: controller)
        let isPointer = mode == .trackpad || mode == .tablet
        // Layouts may share a transport (e.g. IIDX and the generic gamepad).
        // Release the old surface before handing that stream to the new one.
        orbit.clear(emit: true)
        air.clear(emit: true)
        if !surface.isHidden { surface.clear(emit: true) }
        gamepad.clear(emit: true)
        if mode != transport.mode {
            midi.clear()
            let pointerMode: PointerMode = isPointer ? mode : .keyboard
            if pointer.mode != pointerMode { pointer.mode = pointerMode }
            transport.selectMode(mode)
        }
        pointer.isHidden = !isPointer
        midi.isHidden = mode != .midi
        gamepad.isHidden = layout != .gamepad
        gamepad.connected = transport.connected && layout == .gamepad
        orbit.isHidden = mode != .orbit
        air.isHidden = rhythm != .air
        surface.isHidden = rhythm == nil || rhythm == .air
        slideButton.isHidden = surface.isHidden
        guard let rhythm else { return }
        let profile = bindings(rhythm)
        if rhythm == .air {
            air.configure(keys: profile.keys, native: controller)
            return
        }
        if let key = layout.slidePreferenceKey {
            setSliding(UserDefaults.standard.bool(forKey: key))
        }
        if rhythm == .taiko {
            surface.setKeys(profile.keys, taiko: true)
            return
        }
        if rhythm == .iidx || rhythm == .sdvx {
            let preset: ArcadeGeometry.Preset = rhythm == .iidx ? .iidx : .sdvx
            let right = UserDefaults.standard.bool(forKey: "iidxScratchRight")
            let arcade = ArcadeGeometry(bounds: .zero, preset: preset, scratchRight: right)
            surface.setKeys(arcade.keys, preset: preset, scratchRight: right,
                            mapping: profile.mapping, analog: controller,
                            analogTurn: UserDefaults.standard.bool(forKey: "sdvxAnalogTurn"),
                            laserLever: !controller && UserDefaults.standard.bool(forKey: "sdvxLaserLever"),
                            laserSensitivity: laserSensitivity)
            return
        }
        surface.setKeys(profile.keys)
    }
}

private final class PadSurface: UIView {
    var onTap: (() -> Void)?
    var onDown: ((String) -> Void)?
    var onUp: ((String) -> Void)?
    var onReset: (() -> Void)?

    var onController: ((GamepadFrame) -> Void)?
    private var axes = EncoderAxes()
    private let buttons: [GamepadButton] = [.a, .b, .x, .y, .lb, .rb, .lt]
    private var analog = false
    private var analogTurn = false
    private var mapping: [String: String] = [:]
    private var keys: [String] = []
    private var padViews: [UILabel] = []
    private var isTaiko = false
    private var drumLayers: [CAShapeLayer] = []
    private var arcadePreset: ArcadeGeometry.Preset?
    private var scratchRight = false
    private var dialViews: [UILabel] = []
    private var knobFaces: [UIView] = []
    private var scratchCaption: UILabel?
    private var scratchAngle: CGFloat = 0
    private var leverSprings: [Int: UIViewPropertyAnimator] = [:]
    private var laserLever = false
    private var laserSensitivity: CGFloat = 1
    private var leverTimer: DispatchSourceTimer?
    private struct DialTouch {
        let index: Int
        let startX: CGFloat
        var lastX: CGFloat
        var rotary = RotarySteps()
        var startAngle: CGFloat = 0
        var lastTimestamp: TimeInterval = -.infinity
        var swipe = LaserSwipeSteps()
        var deflection: CGFloat = 0
        var visualAngle: CGFloat = 0
        var nextPulse = TimeInterval.zero

        init(index: Int, x: CGFloat) {
            self.index = index
            startX = x
            lastX = x
        }
    }
    private var dialTouches: [UITouch: DialTouch] = [:]
    private struct PulseQueue {
        let id = UUID()
        var pending: [String] = []
        var held: String?
        var direction: String?
        var running = false
    }
    private var pulseQueues: [Int: PulseQueue] = [:]
    private var pulseGeneration = 0
    private var samples: [UITouch: CGPoint] = [:]
    private var ownership = PadOwnership<UITouch>()
    var sliding = false {
        didSet { if oldValue != sliding { clear(emit: true) } }
    }
    private var arcade: ArcadeGeometry? {
        arcadePreset.map { ArcadeGeometry(bounds: bounds, preset: $0, scratchRight: scratchRight) }
    }
    private var geometry: PadGeometry {
        PadGeometry(bounds: bounds, keyCount: keys.count, taiko: isTaiko, arcade: arcade)
    }
    private var previousLayoutBounds = CGRect.null

    override init(frame: CGRect = .zero) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isExclusiveTouch = false
        backgroundColor = .clear
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func setKeys(_ keys: [String], taiko: Bool = false, preset: ArcadeGeometry.Preset? = nil, scratchRight: Bool = false,
                 mapping: [String: String] = [:], analog: Bool = false, analogTurn: Bool = false,
                 laserLever: Bool = false, laserSensitivity: CGFloat = 1) {
        clear(emit: false)
        self.analog = analog
        self.analogTurn = analogTurn
        self.mapping = mapping
        self.keys = keys.map { mapping[$0] ?? $0 }
        isTaiko = taiko
        arcadePreset = preset
        self.scratchRight = scratchRight
        self.laserLever = laserLever
        self.laserSensitivity = laserSensitivity
        knobFaces.removeAll()
        scratchCaption = nil
        scratchAngle = 0
        dialViews.forEach { $0.removeFromSuperview() }
        dialViews = (arcade?.dials ?? []).enumerated().map { index, dial in
            let label = UILabel()
            let marker = preset == .sdvx && laserLever ? " ⇆" : ""
            let name = dial.label + marker
            let pair = [dial.counterclockwise, dial.clockwise].map { RhythmBindings.label(mapping[$0] ?? $0) }
            let captionText = analog ? (index == 0 ? "Axis X" : "Axis Y") : pair.joined(separator: " / ")
            label.text = "\n\n" + name + "\n" + captionText
            label.numberOfLines = 4
            label.textAlignment = .center
            label.font = .monospacedSystemFont(ofSize: 14, weight: .semibold)
            label.adjustsFontSizeToFitWidth = true
            label.textColor = .white
            label.backgroundColor = dial.label == "VOL-R" ? UIColor.systemPink.withAlphaComponent(0.36) :
                UIColor.systemBlue.withAlphaComponent(0.36)
            label.layer.borderWidth = 2
            label.layer.borderColor = label.backgroundColor?.withAlphaComponent(0.95).cgColor
            label.clipsToBounds = true
            let knob = UIView()
            knob.backgroundColor = dial.label == "VOL-R" ? UIColor.systemPink.withAlphaComponent(0.83) :
                UIColor.systemBlue.withAlphaComponent(0.83)
            if preset == .iidx {
                knob.backgroundColor = UIColor(red: 0.08, green: 0.15, blue: 0.24, alpha: 1)
                label.text = nil
            }
            knob.layer.borderWidth = preset == .iidx ? 4 : 2
            knob.layer.borderColor = UIColor.white.withAlphaComponent(0.76).cgColor
            let tick = UIView()
            tick.backgroundColor = .white
            tick.layer.cornerRadius = 1
            knob.addSubview(tick)
            label.addSubview(knob)
            if preset == .iidx {
                let caption = UILabel()
                caption.text = "SCRATCH · " + captionText
                caption.textColor = .white
                caption.textAlignment = .center
                caption.font = .monospacedSystemFont(ofSize: 12, weight: .semibold)
                caption.adjustsFontSizeToFitWidth = true
                label.addSubview(caption)
                scratchCaption = caption
            }
            knobFaces.append(knob)
            addSubview(label)
            return label
        }
        drumLayers.forEach { $0.removeFromSuperlayer() }
        drumLayers = taiko ? keys.map { _ in
            let shape = CAShapeLayer()
            shape.strokeColor = UIColor(white: 0.10, alpha: 1).cgColor
            shape.lineWidth = 2
            layer.addSublayer(shape)
            return shape
        } : []
        padViews.forEach { $0.removeFromSuperview() }
        padViews = self.keys.enumerated().map { lane, key in
            let label = UILabel()
            label.text = analog ? buttons[lane].rawValue : RhythmBindings.label(key)
            label.textAlignment = .center
            label.font = .monospacedSystemFont(ofSize: 24, weight: .semibold)
            label.textColor = .white
            label.adjustsFontSizeToFitWidth = true
            label.minimumScaleFactor = 0.45
            label.layer.cornerRadius = preset == .sdvx ? 0 : 10
            label.layer.masksToBounds = true
            label.isUserInteractionEnabled = false
            addSubview(label)
            return label
        }
        for lane in arcade?.hitOrder.reversed() ?? Array(keys.indices).reversed() {
            bringSubviewToFront(padViews[lane])
        }
        for lane in keys.indices { refresh(lane) }
        setNeedsLayout()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        if previousLayoutBounds != bounds {
            if !samples.isEmpty || !dialTouches.isEmpty || !pulseQueues.isEmpty { clear(emit: true) }
            previousLayoutBounds = bounds
        }
        guard !keys.isEmpty else { return }
        if isTaiko {
            layoutDrum()
            return
        }
        if let arcade {
            for (label, frame) in zip(padViews, arcade.pads) { label.frame = frame }
            for (label, dial) in zip(dialViews, arcade.dials) {
                label.frame = dial.frame
                label.layer.cornerRadius = dial.frame.width / 2
            }
            for (index, knob) in knobFaces.enumerated() {
                let size = dialViews[index].bounds.size
                let scratch = arcadePreset == .iidx
                let diameter = scratch ? size.width * 0.86 : min(48, size.width * 0.42)
                knob.bounds = CGRect(x: 0, y: 0, width: diameter, height: diameter)
                knob.center = CGPoint(x: size.width / 2, y: size.height * (scratch ? 0.50 : 0.30))
                knob.layer.cornerRadius = diameter / 2
                knob.subviews.first?.frame = CGRect(x: diameter / 2 - 1.5, y: scratch ? 10 : 4,
                                                   width: 3, height: diameter * (scratch ? 0.15 : 0.26))
                if scratch { scratchCaption?.frame = CGRect(x: 10, y: size.height / 2 - 12, width: max(0, size.width - 20), height: 24) }
            }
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
        if let arcadePreset {
            let dark = arcadePreset == .iidx && !lane.isMultiple(of: 2)
            let fx = arcadePreset == .sdvx && lane >= 4
            padViews[lane].backgroundColor = pressed ? UIColor.systemTeal :
                dark ? UIColor(red: 0.18, green: 0.22, blue: 0.29, alpha: 1) :
                fx ? UIColor.systemOrange : UIColor(white: 0.92, alpha: 1)
            padViews[lane].textColor = dark && !pressed ? .white : .black
            return
        }
        let isCenter = keys.count == 7 && lane == 3
        padViews[lane].backgroundColor = pressed ?
            UIColor(red: 0.46, green: 0.88, blue: 0.76, alpha: 1) :
            isCenter ? UIColor(red: 0.19, green: 0.27, blue: 0.34, alpha: 1) :
            UIColor(red: 0.13, green: 0.17, blue: 0.23, alpha: 1)
        padViews[lane].textColor = pressed ? .black : .white
    }

    func clear(emit: Bool) {
        if analog {
            let held = keys.indices.filter { ownership.isHeld($0) }
            let moved = axes.position != .zero
            axes = EncoderAxes()
            ownership.clear()
            if emit {
                for lane in held { onController?(.button(buttons[lane], false)) }
                if moved { onController?(.stick(.left, .zero)) }
            }
        }
        samples.removeAll(keepingCapacity: true)
        ownership.clear()
        dialTouches.removeAll(keepingCapacity: true)
        stopLeverTimer()
        for spring in leverSprings.values { spring.stopAnimation(true) }
        leverSprings.removeAll()
        for marker in knobFaces { marker.transform = .identity }
        scratchAngle = 0
        pulseQueues.removeAll(keepingCapacity: true)
        pulseGeneration &+= 1
        for dial in dialViews { dial.alpha = 1 }
        for lane in keys.indices { refresh(lane) }
        if emit { onReset?() }
    }

    private func assign(_ touch: UITouch, to lane: Int?) {
        let events = ownership.assign(touch, to: lane)
        for event in events {
            switch event {
            case .down(let lane):
                refresh(lane)
                if analog { onController?(.button(buttons[lane], true)) } else { onDown?(keys[lane]) }
            case .up(let lane):
                refresh(lane)
                if analog { onController?(.button(buttons[lane], false)) } else { onUp?(keys[lane]) }
            }
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches where samples[touch] == nil {
            let point = touch.location(in: self)
            if let arcade, let index = arcade.dials.firstIndex(where: { $0.contains(point) }) {
                guard !dialTouches.values.contains(where: { $0.index == index }) else { continue }
                stopLeverSpring(index)
                var input = DialTouch(index: index, x: point.x)
                input.startAngle = scratchAngle
                input.lastTimestamp = touch.timestamp
                _ = input.rotary.update(angle: arcade.dials[index].angle(at: point))
                dialTouches[touch] = input
                dialViews[index].alpha = 0.75
                if arcadePreset == .sdvx && laserLever { startLeverTimer() }
                onTap?()
                continue
            }
            let lane = geometry.lane(at: point)
            guard lane != nil || sliding else { continue }
            let initialPress = lane.map { !ownership.isHeld($0) } ?? false
            samples[touch] = point
            assign(touch, to: lane)
            if initialPress { onTap?() }
        }
    }

    private func sweep(_ touches: Set<UITouch>, event: UIEvent?) {
        guard sliding || !dialTouches.isEmpty else { return }
        let ordered = touches.flatMap { touch in
            (event?.coalescedTouches(for: touch) ?? []).map { (touch, $0) } + [(touch, touch)]
        }.enumerated().sorted {
            let left = $0.element.1.timestamp
            let right = $1.element.1.timestamp
            return left == right ? $0.offset < $1.offset : left < right
        }
        for (_, (touch, sample)) in ordered {
            let point = sample.location(in: self)
            if var input = dialTouches[touch], let dial = arcade?.dials[input.index] {
                guard sample.timestamp > input.lastTimestamp else { continue }
                input.lastTimestamp = sample.timestamp
                if analog {
                    let delta: CGFloat
                    if arcadePreset == .sdvx && !analogTurn {
                        delta = (point.x - input.lastX) / max(1, dial.frame.width * 2)
                    } else {
                        let previous = input.rotary.travel
                        _ = input.rotary.update(angle: dial.angle(at: point))
                        delta = (input.rotary.travel - previous) / (2 * .pi)
                    }
                    input.lastX = point.x
                    dialTouches[touch] = input
                    let gain = arcadePreset == .sdvx ? laserSensitivity : 1
                    if let value = axes.turn(input.index, by: delta * gain) {
                        let angle = CGFloat(value[input.index]) * .pi / 32767
                        knobFaces[input.index].transform = CGAffineTransform(rotationAngle: angle)
                        onController?(.stick(.left, value))
                    }
                    continue
                }
                let steps: Int
                if arcadePreset == .sdvx {
                    if laserLever {
                        let previousDirection = LaserLever.direction(for: input.deflection)
                        input.deflection = LaserLever.deflection(deltaX: point.x - input.startX,
                                                                 width: dial.frame.width, sensitivity: laserSensitivity)
                        let direction = LaserLever.direction(for: input.deflection)
                        if direction != previousDirection {
                            stopPulses(dial: input.index)
                            // The prior direction cannot remain held into neutral or a reversal.
                            guard dialTouches[touch] != nil else { continue }
                            input.nextPulse = 0
                        }
                        knobFaces[input.index].transform = CGAffineTransform(
                            translationX: input.deflection * dial.frame.width * 0.27, y: 0
                        )
                        steps = 0
                    } else {
                        steps = input.swipe.update(deltaX: point.x - input.lastX,
                                                   width: dial.frame.width, sensitivity: laserSensitivity)
                    }
                } else {
                    steps = input.rotary.update(angle: dial.angle(at: point))
                    scratchAngle = (input.startAngle + input.rotary.travel).truncatingRemainder(dividingBy: 2 * .pi)
                    knobFaces[input.index].transform = CGAffineTransform(rotationAngle: scratchAngle)
                }
                input.lastX = point.x
                if steps != 0, arcadePreset == .sdvx {
                    input.visualAngle += CGFloat(steps) * RotarySteps.step
                    knobFaces[input.index].transform = CGAffineTransform(rotationAngle: input.visualAngle)
                }
                dialTouches[touch] = input
                if steps != 0 {
                    enqueuePulses(steps > 0 ? dial.clockwise : dial.counterclockwise,
                                  count: abs(steps), dial: input.index)
                }
                continue
            }
            guard let previous = samples[touch] else { continue }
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
        for touch in touches {
            if samples.removeValue(forKey: touch) != nil { assign(touch, to: nil) }
            if let input = dialTouches.removeValue(forKey: touch) {
                dialViews[input.index].alpha = 1
                if arcadePreset == .sdvx && laserLever {
                    stopPulses(dial: input.index)
                    recenterLever(input.index)
                }
            }
        }
        if dialTouches.isEmpty { stopLeverTimer() }
    }

    private func stopLeverSpring(_ dial: Int) {
        guard let spring = leverSprings.removeValue(forKey: dial) else { return }
        spring.stopAnimation(true)
        knobFaces[dial].transform = .identity
    }

    private func recenterLever(_ dial: Int) {
        guard knobFaces.indices.contains(dial) else { return }
        stopLeverSpring(dial)
        if UIAccessibility.isReduceMotionEnabled {
            knobFaces[dial].transform = .identity
            return
        }
        let knob = knobFaces[dial]
        let spring = UIViewPropertyAnimator(duration: 0.36, dampingRatio: 0.58) {
            knob.transform = .identity
        }
        leverSprings[dial] = spring
        spring.addCompletion { [weak self, weak spring] _ in
            guard let self, self.leverSprings[dial] === spring else { return }
            self.leverSprings.removeValue(forKey: dial)
        }
        spring.startAnimation()
    }

    private func stopPulses(dial: Int) {
        if let key = pulseQueues.removeValue(forKey: dial)?.held { onUp?(key) }
    }

    private func startLeverTimer() {
        guard leverTimer == nil else { return }
        let timer = DispatchSource.makeTimerSource(queue: .main)
        timer.schedule(deadline: .now(), repeating: .milliseconds(12), leeway: .milliseconds(2))
        timer.setEventHandler { [weak self] in self?.tickLevers() }
        leverTimer = timer
        timer.resume()
    }

    private func stopLeverTimer() {
        leverTimer?.cancel()
        leverTimer = nil
    }

    private func tickLevers() {
        guard let arcade else { return }
        let now = ProcessInfo.processInfo.systemUptime
        for (touch, var input) in Array(dialTouches) {
            guard let interval = LaserLever.interval(deflection: input.deflection),
                  now >= input.nextPulse else { continue }
            let dial = arcade.dials[input.index]
            input.nextPulse = now + interval
            dialTouches[touch] = input
            enqueuePulses(input.deflection < 0 ? dial.counterclockwise : dial.clockwise, count: 1, dial: input.index)
        }
    }

    private func enqueuePulses(_ original: String, count: Int, dial: Int) {
        let key = mapping[original] ?? original
        if arcadePreset == .iidx, let previous = pulseQueues[dial]?.direction, previous != key {
            let generation = pulseGeneration
            stopPulses(dial: dial)
            guard generation == pulseGeneration else { return }
        }
        var queue = pulseQueues[dial, default: PulseQueue()]
        queue.direction = key
        // At most 100 ms of delayed scratch steps; preserve real angular
        // travel in the model, but don't replay stale keyboard inputs.
        let capacity = arcadePreset == .iidx ? 4 : laserLever ? 1 : 6
        let room = max(0, capacity - queue.pending.count)
        queue.pending.append(contentsOf: repeatElement(key, count: min(count, room)))
        let start = !queue.running
        queue.running = true
        pulseQueues[dial] = queue
        if start { playNextPulse(dial: dial, generation: pulseGeneration, id: queue.id) }
    }

    private func playNextPulse(dial: Int, generation: Int, id: UUID) {
        guard generation == pulseGeneration, var queue = pulseQueues[dial], queue.id == id else { return }
        guard !queue.pending.isEmpty else {
            pulseQueues.removeValue(forKey: dial)
            return
        }
        let key = queue.pending.removeFirst()
        queue.held = key
        pulseQueues[dial] = queue
        onDown?(key)
        // A short visible hold instead of a same-tick down/up. Each rotary
        // schedules its own pulse train without blocking other inputs.
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.018) { [weak self] in
            guard let self, generation == self.pulseGeneration, self.pulseQueues[dial]?.id == id,
                  self.pulseQueues[dial]?.held == key else { return }
            self.pulseQueues[dial]?.held = nil
            self.onUp?(key)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.007) { [weak self] in
                self?.playNextPulse(dial: dial, generation: generation, id: id)
            }
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        clear(emit: true)
    }
}
