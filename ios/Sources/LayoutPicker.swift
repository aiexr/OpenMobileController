import Foundation

enum ControllerLayout: Equatable {
    case rhythm(RhythmLayout)
    case trackpad, tablet, gamepad, midi, orbit

    static let groups: [(title: String, layouts: [ControllerLayout])] = [
        ("Rhythm", [.rhythm(.four), .rhythm(.seven), .rhythm(.taiko)]),
        ("Arcade", [.rhythm(.iidx), .rhythm(.sdvx), .rhythm(.air), .orbit]),
        ("Devices", [.gamepad, .trackpad, .tablet, .midi])
    ]

    var name: String {
        switch self {
        case .rhythm(let layout): return layout.rawValue
        case .trackpad: return "Trackpad"
        case .tablet: return "Tablet"
        case .gamepad: return "Gamepad"
        case .midi: return "MIDI"
        case .orbit: return "Orbit"
        }
    }

    var rhythmLayout: RhythmLayout? {
        if case .rhythm(let layout) = self { return layout }
        return nil
    }

    func mode(controller: Bool) -> PointerMode {
        switch self {
        case .rhythm(.iidx), .rhythm(.sdvx): return controller ? .gamepad : .keyboard
        case .rhythm(.air): return controller ? .slider : .keyboard
        case .rhythm: return .keyboard
        case .trackpad: return .trackpad
        case .tablet: return .tablet
        case .gamepad: return .gamepad
        case .midi: return .midi
        case .orbit: return .orbit
        }
    }

    // Keep the original saved keys independent of the order of the menu.
    var slidePreferenceKey: String? {
        switch self {
        case .rhythm(.four): return "slideAcrossPads.mania4k"
        case .rhythm(.seven): return "slideAcrossPads.mania7k"
        case .rhythm(.taiko): return "slideAcrossPads.taiko"
        case .rhythm(.iidx): return "slideAcrossPads.iidx"
        case .rhythm(.sdvx): return "slideAcrossPads.sdvx"
        default: return nil
        }
    }
}

#if canImport(UIKit)
import UIKit

final class LayoutPicker: UIViewController, UIPopoverPresentationControllerDelegate {
    private let current: ControllerLayout
    private let select: (ControllerLayout) -> Void
    private let groups = UIStackView()

    init(from button: UIButton, current: ControllerLayout, select: @escaping (ControllerLayout) -> Void) {
        self.current = current
        self.select = select
        super.init(nibName: nil, bundle: nil)
        modalPresentationStyle = .popover
        overrideUserInterfaceStyle = .dark
        preferredContentSize = CGSize(width: 480, height: 232)
        popoverPresentationController?.sourceView = button
        popoverPresentationController?.sourceRect = button.bounds
        popoverPresentationController?.permittedArrowDirections = .up
        popoverPresentationController?.delegate = self
    }

    required init?(coder: NSCoder) { fatalError("Storyboard initialization is not supported") }

    func adaptivePresentationStyle(for controller: UIPresentationController,
                                   traitCollection: UITraitCollection) -> UIModalPresentationStyle { .none }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.tintColor = .systemMint
        let scroll = UIScrollView()
        scroll.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scroll)
        groups.translatesAutoresizingMaskIntoConstraints = false
        groups.spacing = 12
        scroll.addSubview(groups)
        let safe = view.safeAreaLayoutGuide
        let content = scroll.contentLayoutGuide
        NSLayoutConstraint.activate([
            scroll.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            scroll.topAnchor.constraint(equalTo: safe.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            groups.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 14),
            groups.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -14),
            groups.topAnchor.constraint(equalTo: content.topAnchor, constant: 14),
            groups.bottomAnchor.constraint(equalTo: content.bottomAnchor, constant: -12),
            groups.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -28)
        ])
        for group in ControllerLayout.groups {
            let column = UIStackView()
            column.axis = .vertical
            let heading = UILabel()
            heading.font = .preferredFont(forTextStyle: .subheadline)
            heading.adjustsFontForContentSizeCategory = true
            heading.textColor = .secondaryLabel
            heading.text = group.title
            heading.accessibilityTraits.insert(.header)
            let inset = UIView()
            inset.addSubview(heading)
            heading.translatesAutoresizingMaskIntoConstraints = false
            NSLayoutConstraint.activate([
                heading.leadingAnchor.constraint(equalTo: inset.leadingAnchor, constant: 10),
                heading.trailingAnchor.constraint(lessThanOrEqualTo: inset.trailingAnchor),
                heading.topAnchor.constraint(equalTo: inset.topAnchor),
                heading.bottomAnchor.constraint(equalTo: inset.bottomAnchor, constant: -5)
            ])
            column.addArrangedSubview(inset)
            for layout in group.layouts {
                let selected = layout == current
                var style: UIButton.Configuration = selected ? .tinted() : .plain()
                style.title = layout.name
                style.contentInsets = NSDirectionalEdgeInsets(top: 6, leading: 10, bottom: 6, trailing: 8)
                style.baseForegroundColor = selected ? .systemMint : .label
                if selected {
                    style.image = UIImage(systemName: "checkmark")
                    style.imagePlacement = .trailing
                    style.imagePadding = 6
                }
                let button = UIButton(configuration: style)
                button.addAction(UIAction { [weak self] _ in
                    guard let self else { return }
                    self.dismiss(animated: true) { [select] in
                        if !selected { select(layout) }
                    }
                }, for: .touchUpInside)
                button.accessibilityLabel = layout.name
                if selected { button.accessibilityTraits.insert(.selected) }
                button.contentHorizontalAlignment = .leading
                button.heightAnchor.constraint(greaterThanOrEqualToConstant: 44).isActive = true
                column.addArrangedSubview(button)
            }
            groups.addArrangedSubview(column)
        }
    }

    override func viewWillLayoutSubviews() {
        super.viewWillLayoutSubviews()
        let stacked = view.bounds.width < 420 || traitCollection.preferredContentSizeCategory.isAccessibilityCategory
        groups.axis = stacked ? .vertical : .horizontal
        groups.distribution = stacked ? .fill : .fillEqually
        groups.alignment = stacked ? .fill : .top
    }
}
#endif
