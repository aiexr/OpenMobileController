import CoreGraphics
import Foundation

enum MIDIInstrument: String {
    case piano = "Piano", drums = "Drum"

    func wire(note: Int, down: Bool) -> String {
        "\(down ? "D" : "U") \(rawValue)\(note)\n"
    }
}

struct MIDIGeometry {
    struct Key {
        let frame: CGRect
        let note: Int
        let label: String
        var black = false
    }

    static let dimensions = 1...8
    var instrument = MIDIInstrument.piano
    var rows = 4
    var columns = 4
    var drumBase = 36
    // FL Studio labels MIDI 60 as C5.
    private(set) var octave = 5

    func octaves(in bounds: CGRect) -> Int { bounds.width >= 900 ? 2 : 1 }

    mutating func shiftOctave(by delta: Int, in bounds: CGRect) {
        octave = min(10 - octaves(in: bounds), max(0, octave + delta))
    }

    func keys(in bounds: CGRect) -> [Key] {
        guard !bounds.isEmpty else { return [] }
        if instrument == .drums {
            let w = bounds.width / CGFloat(columns)
            let h = bounds.height / CGFloat(rows)
            // FPC pad 1 is at the bottom left. Continue across, then up.
            return (0..<(rows * columns)).map { index in
                let x = bounds.minX + CGFloat(index % columns) * w
                let y = bounds.minY + CGFloat(rows - 1 - index / columns) * h
                return Key(frame: CGRect(x: x, y: y, width: w, height: h),
                           note: drumBase + index, label: String(index + 1))
            }
        }

        let count = 7 * octaves(in: bounds) + 1
        let w = bounds.width / CGFloat(count)
        let names = ["C", "D", "E", "F", "G", "A", "B"]
        let offsets = [0, 2, 4, 5, 7, 9, 11]
        var white: [Key] = [], black: [Key] = []
        for i in 0..<count {
            let step = i % 7
            let number = octave + i / 7
            let note = number * 12 + offsets[step]
            let frame = CGRect(x: bounds.minX + CGFloat(i) * w, y: bounds.minY, width: w, height: bounds.height)
            white.append(Key(frame: frame, note: note, label: names[step] + String(number)))
            if i < count - 1 && step != 2 && step != 6 {
                let sharp = CGRect(x: frame.maxX - w * 0.3, y: frame.minY, width: w * 0.6, height: frame.height * 0.6)
                black.append(Key(frame: sharp, note: note + 1, label: names[step] + "♯" + String(number), black: true))
            }
        }
        return white + black
    }

    static func note(at point: CGPoint, in keys: [Key]) -> Int? {
        // Last drawn wins where the black keys overlap the white ones.
        keys.last { $0.frame.contains(point) }?.note
    }
}
