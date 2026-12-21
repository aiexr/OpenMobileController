import CoreGraphics
import Foundation

@main
enum MIDIGeometryTests {
    static func main() {
        let phone = CGRect(x: 4, y: 48, width: 720, height: 240)
        let tablet = CGRect(x: 0, y: 48, width: 1024, height: 512)
        var layout = MIDIGeometry()
        let keys = layout.keys(in: phone)
        precondition(keys.map(\.note).sorted() == Array(60...72))
        precondition(keys.first?.label == "C5")
        precondition(layout.keys(in: tablet).map(\.note).sorted() == Array(60...84))
        precondition(MIDIGeometry.note(at: CGPoint(x: 94, y: 59), in: keys) == 61)
        precondition(MIDIGeometry.note(at: CGPoint(x: 93, y: 270), in: keys) == 60)
        precondition(MIDIGeometry.note(at: CGPoint(x: 95, y: 270), in: keys) == 62)
        precondition(MIDIGeometry.note(at: CGPoint(x: 94, y: 40), in: keys) == nil)
        layout.shiftOctave(by: -1, in: phone)
        precondition(layout.keys(in: phone).first?.note == 48)
        for _ in 0..<10 { layout.shiftOctave(by: -1, in: phone) }
        precondition(layout.keys(in: phone).first?.note == 0)
        for _ in 0..<12 { layout.shiftOctave(by: 1, in: phone) }
        precondition(layout.keys(in: phone).map(\.note).max() == 120)
        layout.shiftOctave(by: 0, in: tablet)
        precondition(layout.keys(in: tablet).map(\.note).max() == 120)

        layout.instrument = .drums
        for rows in MIDIGeometry.dimensions {
            for columns in MIDIGeometry.dimensions {
                layout.rows = rows
                layout.columns = columns
                let pads = layout.keys(in: phone)
                precondition(pads.map(\.note) == Array(36..<(36 + rows * columns)))
                precondition(MIDIGeometry.note(at: CGPoint(x: 5, y: 287), in: pads) == 36)
                precondition(MIDIGeometry.note(at: CGPoint(x: 723, y: 49), in: pads) == 35 + rows * columns)
                for pad in pads {
                    let center = CGPoint(x: pad.frame.midX, y: pad.frame.midY)
                    precondition(MIDIGeometry.note(at: center, in: pads) == pad.note)
                }
            }
        }
        layout.drumBase = 64
        precondition(layout.keys(in: phone).last?.note == 127)
        print("MIDI piano and drum geometry passed")
    }
}
