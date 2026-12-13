import Foundation
import CoreGraphics

@main
enum TaikoGeometryTests {
    static func main() {
        for size in [CGSize(width: 700, height: 240), CGSize(width: 300, height: 650), CGSize(width: 980, height: 680)] {
            let bounds = CGRect(origin: CGPoint(x: 7, y: 11), size: size)
            let drum = TaikoGeometry(bounds: bounds)
            let r = drum.radius
            let center = drum.center
            func lane(_ x: CGFloat, _ y: CGFloat) -> Int? {
                drum.lane(at: CGPoint(x: center.x + x * r, y: center.y + y * r))
            }

            precondition(drum.radius > 0)
            precondition(bounds.contains(CGPoint(x: center.x - r, y: center.y)))
            precondition(bounds.contains(CGPoint(x: center.x + r, y: center.y)))
            precondition(bounds.contains(CGPoint(x: center.x, y: center.y - r)))
            precondition(lane(-0.60, -0.60) == 0)
            precondition(lane(-0.25, -0.25) == 1)
            precondition(lane(0.25, -0.25) == 2)
            precondition(lane(0.60, -0.60) == 3)
            precondition(lane(0, 0) == 2)
            precondition(lane(0, -0.66) == 2)
            precondition(lane(0, -0.68) == 3)
            precondition(lane(0.91, -0.91) == nil)
            precondition(lane(0, -1.01) == nil)
            precondition(lane(-0.30, 0.02) == nil)
        }
        precondition(TaikoGeometry(bounds: .zero).lane(at: .zero) == nil)
        precondition(TaikoGeometry.keys == ["KeyD", "KeyF", "KeyJ", "KeyK"])
        let artboard = CGRect(x: 0, y: 0, width: 700, height: 300)
        for count in [4, 7] {
            let lanes = PadGeometry(bounds: artboard, keyCount: count, taiko: false)
            let start = CGPoint(x: 1, y: 150)
            let end = CGPoint(x: 699, y: 150)
            precondition(padSlideTransitions(enabled: false, geometry: lanes, from: start, to: end).isEmpty)
            precondition(lanes.crossedLanes(from: start, to: end) == (0..<count).map(Optional.some))
            precondition(lanes.crossedLanes(from: end, to: start) == (0..<count).reversed().map(Optional.some))
        }

        let taiko = PadGeometry(bounds: artboard, keyCount: 4, taiko: true)
        let drum = TaikoGeometry(bounds: artboard)
        let lineY = drum.center.y - drum.radius * 0.3
        precondition(taiko.crossedLanes(from: CGPoint(x: 0, y: lineY), to: CGPoint(x: 700, y: lineY)) ==
                     [nil, 0, 1, 2, 3, nil])
        let tangentY = drum.center.y - drum.radius
        precondition(taiko.crossedLanes(from: CGPoint(x: 0, y: tangentY), to: CGPoint(x: 700, y: tangentY)) == [nil])

        var owners = PadOwnership<String>()
        precondition(owners.assign("anchor", to: 1) == [.down(1)])
        precondition(owners.assign("slide", to: 0) == [.down(0)])
        precondition(owners.assign("slide", to: 1) == [.up(0)])
        precondition(owners.assign("slide", to: 2) == [.down(2)])
        precondition(owners.assign("slide", to: nil) == [.up(2)])
        precondition(owners.isHeld(1))
        precondition(owners.assign("anchor", to: nil) == [.up(1)])
        precondition(owners.assign("anchor", to: 1) == [.down(1)])
        owners.clear()
        precondition(!owners.isHeld(1))
        precondition(owners.assign("anchor", to: nil).isEmpty)
        let compact = CGRect(x: 0, y: 0, width: 620, height: 250)
        let leftDeck = ArcadeGeometry(bounds: compact, preset: .iidx, scratchRight: false)
        let rightDeck = ArcadeGeometry(bounds: compact, preset: .iidx, scratchRight: true)
        precondition(leftDeck.keys == ["KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL"])
        precondition(leftDeck.keys == rightDeck.keys)
        precondition(leftDeck.dials[0].frame.maxX < leftDeck.pads[0].minX)
        precondition(rightDeck.dials[0].frame.minX > rightDeck.pads[6].maxX)
        precondition(!leftDeck.dials[0].contains(leftDeck.dials[0].frame.origin))
        let deck = PadGeometry(bounds: compact, keyCount: 7, taiko: false, arcade: leftDeck)
        let darkPad = leftDeck.pads[1]
        precondition(darkPad.width >= leftDeck.pads[0].width * 0.80)
        precondition(darkPad.height >= compact.height * 0.45)
        precondition(deck.lane(at: CGPoint(x: darkPad.midX, y: darkPad.maxY - 2)) == 1)
        let slide = deck.crossedLanes(from: CGPoint(x: leftDeck.pads[0].midX, y: darkPad.maxY - 2),
                                     to: CGPoint(x: leftDeck.pads[6].midX, y: darkPad.maxY - 2))
        precondition(slide.compactMap { $0 } == Array(0...6))

        let sdvx = ArcadeGeometry(bounds: compact, preset: .sdvx, scratchRight: false)
        precondition(sdvx.keys == ["KeyD", "KeyF", "KeyJ", "KeyK", "KeyC", "KeyM"])
        precondition(sdvx.dials.map(\.counterclockwise) == ["KeyQ", "KeyU"])
        precondition(sdvx.dials.map(\.clockwise) == ["KeyE", "KeyO"])
        precondition(!sdvx.dials[0].frame.intersects(sdvx.dials[1].frame))
        precondition(sdvx.pads.allSatisfy { pad in sdvx.dials.allSatisfy { !$0.frame.intersects(pad) } })
        for size in [CGSize(width: 620, height: 180), CGSize(width: 800, height: 300), CGSize(width: 1100, height: 640)] {
            let screen = CGRect(origin: CGPoint(x: 2, y: 3), size: size)
            let layout = ArcadeGeometry(bounds: screen, preset: .sdvx, scratchRight: false)
            precondition(layout.dials.allSatisfy { $0.frame.minY == screen.minY && $0.frame.maxY < layout.pads[0].minY })
            precondition(layout.pads.allSatisfy { screen.contains($0) })
            precondition(layout.pads[0].height >= size.height * 0.37)
            precondition(layout.pads[4].height >= size.height * 0.22)
            precondition(!layout.pads[0].intersects(layout.pads[4]))
        }

        var rotary = RotarySteps()
        precondition(rotary.update(angle: .pi - 0.2) == 0)
        precondition(rotary.update(angle: -.pi + 0.2) == 1)
        precondition(rotary.update(angle: .pi - 0.35) < 0)
        let beforeCenter = rotary.travel
        _ = rotary.update(angle: nil)
        precondition(rotary.update(angle: .pi) == 0)
        precondition(rotary.travel == beforeCenter)
        var rapid = RotarySteps()
        precondition(rapid.update(angle: 0) == 0)
        precondition(rapid.update(angle: .pi * 0.75) == 9)
        precondition(rapid.update(angle: 0) == -9)
        var revolutions = RotarySteps()
        _ = revolutions.update(angle: 0)
        var signedSteps = 0
        for index in 1...48 {
            let angle = CGFloat(index) * .pi / 8
            signedSteps += revolutions.update(angle: atan2(sin(angle), cos(angle)))
        }
        precondition(abs(revolutions.travel - 6 * .pi) < 1e-9)
        precondition(signedSteps == 72)
        for index in stride(from: 47, through: 0, by: -1) {
            let angle = CGFloat(index) * .pi / 8
            signedSteps += revolutions.update(angle: atan2(sin(angle), cos(angle)))
        }
        precondition(abs(revolutions.travel) < 1e-9)
        precondition(signedSteps == 0)
        var swipe = LaserSwipeSteps()
        precondition(swipe.update(deltaX: 5, width: 120, sensitivity: 1) == 0)
        precondition(swipe.update(deltaX: 6, width: 120, sensitivity: 1) == 1)
        precondition(swipe.update(deltaX: -120, width: 120, sensitivity: 1) == -3)
        precondition(LaserLever.deflection(deltaX: 500, width: 100, sensitivity: 1) == 1)
        precondition(LaserLever.interval(deflection: 0) == nil)
        precondition(LaserLever.direction(for: -0.6) == -1)
        precondition(LaserLever.direction(for: -0.09) == 0)
        precondition(LaserLever.direction(for: 0.09) == 0)
        precondition(LaserLever.direction(for: 0.6) == 1)
        precondition(LaserLever.interval(deflection: 0.9)! < LaserLever.interval(deflection: 0.3)!)
        print("Pad geometry, sliding, ownership and arcade controls tests passed.")
    }
}
