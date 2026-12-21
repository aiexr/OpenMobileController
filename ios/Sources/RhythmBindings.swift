import Foundation
import CoreGraphics

enum RhythmLayout: String, CaseIterable {
    case four = "4K", seven = "7K", taiko = "Taiko", iidx = "IIDX", sdvx = "SDVX", air = "Air Bar"

    var defaults: [String] {
        switch self {
        case .four: return ["KeyD", "KeyF", "KeyJ", "KeyK"]
        case .seven: return ["KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL"]
        case .taiko: return TaikoGeometry.keys
        case .iidx, .sdvx:
            let deck = ArcadeGeometry(bounds: .zero, preset: self == .iidx ? .iidx : .sdvx, scratchRight: false)
            return deck.keys + deck.dials.flatMap { [$0.counterclockwise, $0.clockwise] }
        case .air: return "ASDFGHJKQWERTYUI".map { "Key" + String($0) } + ["Space"]
        }
    }

    var controls: [String] {
        switch self {
        case .four, .seven: return (1...defaults.count).map { "Lane \($0)" }
        case .taiko: return ["Left rim", "Left head", "Right head", "Right rim"]
        case .iidx: return (1...7).map { "Key \($0)" } + ["Scratch ↺", "Scratch ↻"]
        case .sdvx: return ["BT-A", "BT-B", "BT-C", "BT-D", "FX-L", "FX-R",
                            "VOL-L ←", "VOL-L →", "VOL-R ←", "VOL-R →"]
        case .air: return (1...16).map { "Lane \($0)" } + ["Air swipe"]
        }
    }

    var hasController: Bool { self == .sdvx || self == .iidx }
    var outputPreference: String { "controllerOutput." + rawValue }
    var bindingPreference: String { "keyBindings." + rawValue }
}

struct RhythmBindings {
    static let choices = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".map { "Key" + String($0) } + ["Space"]
    let layout: RhythmLayout
    private(set) var keys: [String]

    init(_ layout: RhythmLayout, saved: [String]?) {
        self.layout = layout
        if let saved, saved.count == layout.defaults.count, Set(saved).count == saved.count,
           saved.allSatisfy(Self.choices.contains) {
            keys = saved
        } else {
            keys = layout.defaults
        }
    }

    static func label(_ key: String) -> String { key == "Space" ? key : String(key.suffix(1)) }

    mutating func assign(_ key: String, at index: Int) {
        guard keys.indices.contains(index), Self.choices.contains(key) else { return }
        // A physical key must have a single owner, including pulses from a dial.
        if let other = keys.firstIndex(of: key) { keys.swapAt(index, other) }
        else { keys[index] = key }
    }

    var mapping: [String: String] { Dictionary(uniqueKeysWithValues: zip(layout.defaults, keys)) }
}

struct EncoderAxes {
    private var turns = SIMD2<Double>.zero
    private(set) var position = SIMD2<Int>.zero

    // Encoders wrap at the ends of the axis and stay where the finger lifts.
    mutating func turn(_ index: Int, by delta: CGFloat) -> SIMD2<Int>? {
        guard delta.isFinite, (0...1).contains(index) else { return nil }
        let value = turns[index] + Double(delta)
        turns[index] = value - floor(value + 0.5)
        let next = Int((turns[index] * 65534).rounded())
        guard next != position[index] else { return nil }
        position[index] = next
        return position
    }
}

#if canImport(UIKit)
import UIKit

final class BindingEditor: UITableViewController {
    private var bindings: RhythmBindings
    private let save: (RhythmBindings) -> Void

    init(_ bindings: RhythmBindings, save: @escaping (RhythmBindings) -> Void) {
        self.bindings = bindings
        self.save = save
        super.init(style: .insetGrouped)
        title = bindings.layout.rawValue + " bindings"
        navigationItem.leftBarButtonItem = UIBarButtonItem(systemItem: .cancel, primaryAction: UIAction { [weak self] _ in
            self?.dismiss(animated: true)
        })
        navigationItem.rightBarButtonItem = UIBarButtonItem(systemItem: .save, primaryAction: UIAction { [weak self] _ in
            guard let self else { return }
            self.save(self.bindings)
            self.dismiss(animated: true)
        })
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    override func numberOfSections(in tableView: UITableView) -> Int { 2 }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        section == 0 ? bindings.keys.count : 1
    }

    override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        section == 0 ? "Choosing a key already in use swaps the two bindings." : nil
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = UITableViewCell()
        let button = UIButton(type: .system)
        button.contentHorizontalAlignment = .leading
        let row = indexPath.row
        if indexPath.section == 1 {
            button.setTitle("Restore defaults", for: .normal)
            button.addAction(UIAction { [weak self] _ in
                guard let self else { return }
                self.bindings = RhythmBindings(self.bindings.layout, saved: nil)
                self.tableView.reloadData()
            }, for: .touchUpInside)
        } else {
            let name = bindings.layout.controls[row]
            let current = bindings.keys[row]
            button.setTitle(name + "     " + RhythmBindings.label(current) + " ▾", for: .normal)
            button.showsMenuAsPrimaryAction = true
            button.menu = UIMenu(children: RhythmBindings.choices.map { key in
                UIAction(title: RhythmBindings.label(key), state: key == current ? .on : .off) { [weak self] _ in
                    self?.bindings.assign(key, at: row)
                    self?.tableView.reloadData()
                }
            })
        }
        button.translatesAutoresizingMaskIntoConstraints = false
        cell.contentView.addSubview(button)
        let guide = cell.contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            button.leadingAnchor.constraint(equalTo: guide.leadingAnchor),
            button.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            button.centerYAnchor.constraint(equalTo: cell.contentView.centerYAnchor),
            button.heightAnchor.constraint(equalToConstant: 44)
        ])
        return cell
    }
}
#endif
