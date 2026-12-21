import UIKit

final class MIDISurface: UIView {
    var onNote: ((MIDIInstrument, Int, Bool) -> Void)?
    var onReset: (() -> Void)?
    var onTap: (() -> Void)?

    private let instrument = UISegmentedControl(items: ["Piano", "Drums"])
    private let lower = UIButton(type: .system)
    private let higher = UIButton(type: .system)
    private let range = UILabel()
    private let grid = UIButton(type: .system)
    private let base = UIButton(type: .system)
    private var layout = MIDIGeometry()
    private var keys: [MIDIGeometry.Key] = []
    private var fingers = Set<ObjectIdentifier>()
    private var ownership = PadOwnership<ObjectIdentifier>()
    private var lastBounds = CGRect.null

    override init(frame: CGRect) {
        super.init(frame: frame)
        isMultipleTouchEnabled = true
        isOpaque = false
        let defaults = UserDefaults.standard
        func dimension(_ name: String) -> Int {
            let value = defaults.integer(forKey: name)
            return MIDIGeometry.dimensions.contains(value) ? value : 4
        }
        layout.rows = dimension("midi.rows")
        layout.columns = dimension("midi.columns")
        if let note = defaults.object(forKey: "midi.drumBase") as? Int, (0...64).contains(note) {
            layout.drumBase = note
        }
        instrument.selectedSegmentIndex = 0
        instrument.addAction(UIAction { [weak self] _ in
            guard let self else { return }
            self.layout.instrument = self.instrument.selectedSegmentIndex == 0 ? .piano : .drums
            self.rebuild()
        }, for: .valueChanged)
        for (button, delta) in [(lower, -1), (higher, 1)] {
            button.setTitle(delta < 0 ? "− Oct" : "+ Oct", for: .normal)
            button.accessibilityLabel = delta < 0 ? "Octave down" : "Octave up"
            button.addAction(UIAction { [weak self] _ in
                guard let self else { return }
                self.rebuild(octaveChange: delta)
            }, for: .touchUpInside)
        }
        range.font = .monospacedDigitSystemFont(ofSize: 14, weight: .semibold)
        range.textAlignment = .center
        grid.showsMenuAsPrimaryAction = true
        base.showsMenuAsPrimaryAction = true
        for control in [instrument, lower, range, higher, grid, base] { addSubview(control) }
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func layoutSubviews() {
        super.layoutSubviews()
        if bounds != lastBounds {
            lastBounds = bounds
            rebuild()
        }
    }

    private func rebuild(octaveChange: Int = 0) {
        if !fingers.isEmpty {
            clear()
            onReset?()
        }
        let right = bounds.maxX
        instrument.frame = CGRect(x: 0, y: 5, width: min(200, bounds.width * 0.4), height: 34)
        let piano = layout.instrument == .piano
        for control in [lower, higher, range] { control.isHidden = !piano }
        grid.isHidden = piano
        base.isHidden = piano
        let span = layout.octaves(in: bounds)
        layout.shiftOctave(by: octaveChange, in: bounds)
        lower.frame = CGRect(x: right - 192, y: 0, width: 60, height: 44)
        range.frame = CGRect(x: right - 132, y: 0, width: 72, height: 44)
        higher.frame = CGRect(x: right - 60, y: 0, width: 60, height: 44)
        lower.isEnabled = layout.octave > 0
        higher.isEnabled = layout.octave + span < 10
        range.text = "C\(layout.octave)–C\(layout.octave + span)"
        grid.frame = CGRect(x: right - 186, y: 0, width: 92, height: 44)
        base.frame = CGRect(x: right - 94, y: 0, width: 94, height: 44)
        if !piano { updateDrumMenus() }
        keys = layout.keys(in: CGRect(x: 0, y: 48, width: bounds.width, height: max(0, bounds.height - 48)))
        setNeedsDisplay()
    }

    private func updateDrumMenus() {
        func menu(_ title: String, _ path: WritableKeyPath<MIDIGeometry, Int>, _ key: String,
                  _ values: [Int]) -> UIMenu {
            UIMenu(title: title, children: values.map { value in
                UIAction(title: String(value), state: layout[keyPath: path] == value ? .on : .off) { [weak self] _ in
                    self?.layout[keyPath: path] = value
                    UserDefaults.standard.set(value, forKey: key)
                    self?.rebuild()
                }
            })
        }
        let sizes = Array(MIDIGeometry.dimensions)
        grid.setTitle("\(layout.rows) × \(layout.columns) ▾", for: .normal)
        grid.accessibilityLabel = "\(layout.rows) rows, \(layout.columns) columns"
        grid.menu = UIMenu(children: [menu("Rows", \.rows, "midi.rows", sizes),
                                      menu("Columns", \.columns, "midi.columns", sizes)])
        base.setTitle("Note \(layout.drumBase) ▾", for: .normal)
        base.accessibilityLabel = "First pad note \(layout.drumBase)"
        base.menu = menu("First pad note", \.drumBase, "midi.drumBase", [0, 12, 24, 36, 48, 52, 60, 64])
    }

    override func draw(_ rect: CGRect) {
        let drums = layout.instrument == .drums
        let colors: [UIColor] = [.systemMint, .systemBlue, .systemIndigo, .systemOrange]
        for key in keys where rect.intersects(key.frame) {
            let held = ownership.isHeld(key.note)
            let box = key.frame.insetBy(dx: drums ? 3 : 1, dy: drums ? 3 : 1)
            let path = UIBezierPath(roundedRect: box, cornerRadius: drums ? 10 : 5)
            let accent = drums ? colors[((key.note - layout.drumBase) / layout.columns) % colors.count] : .systemMint
            let fill: UIColor = drums ? accent.withAlphaComponent(0.26) : (key.black ? .black : .white)
            (held ? .systemMint : fill).setFill()
            path.fill()
            if drums {
                accent.withAlphaComponent(0.65).setStroke()
                path.stroke()
            }
            let detail = drums && box.height >= 44
            let text = key.label as NSString
            let size: CGFloat = drums ? min(22, box.height * 0.6) : (key.black ? 11 : 15)
            let ink: UIColor = held || (!drums && !key.black) ? .black : .white
            let style: [NSAttributedString.Key: Any] = [.font: UIFont.systemFont(ofSize: size, weight: .semibold), .foregroundColor: ink]
            let extent = text.size(withAttributes: style)
            let y = drums ? box.midY - extent.height / 2 - (detail ? 7 : 0) : box.maxY - extent.height - 9
            text.draw(at: CGPoint(x: box.midX - extent.width / 2, y: y), withAttributes: style)
            if detail {
                let note = "MIDI \(key.note)" as NSString
                let small: [NSAttributedString.Key: Any] = [.font: UIFont.systemFont(ofSize: 11), .foregroundColor: ink.withAlphaComponent(0.8)]
                note.draw(at: CGPoint(x: box.midX - note.size(withAttributes: small).width / 2, y: box.midY + 6), withAttributes: small)
            }
        }
    }

    func clear() {
        fingers.removeAll()
        ownership.clear()
        setNeedsDisplay()
    }

    private func assign(_ finger: ObjectIdentifier, note: Int?, tap: Bool = false) {
        for event in ownership.assign(finger, to: note) {
            switch event {
            case .down(let n):
                onNote?(layout.instrument, n, true)
                if tap { onTap?() }
            case .up(let n): onNote?(layout.instrument, n, false)
            }
            setNeedsDisplay()
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            guard let note = MIDIGeometry.note(at: touch.location(in: self), in: keys) else { continue }
            fingers.insert(ObjectIdentifier(touch))
            assign(ObjectIdentifier(touch), note: note, tap: true)
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent?) {
        guard layout.instrument == .piano else { return }
        for touch in touches where fingers.contains(ObjectIdentifier(touch)) {
            assign(ObjectIdentifier(touch), note: MIDIGeometry.note(at: touch.location(in: self), in: keys))
        }
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent?) {
        for touch in touches {
            fingers.remove(ObjectIdentifier(touch))
            assign(ObjectIdentifier(touch), note: nil)
        }
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent?) {
        touchesEnded(touches, with: event)
    }
}
