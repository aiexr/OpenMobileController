import Foundation
import CoreGraphics

@main
enum RhythmTests {
    static func main() {
        precondition(Set(RhythmLayout.allCases.map(\.bindingPreference)).count == 6)
        for layout in RhythmLayout.allCases {
            let defaults = layout.defaults
            precondition(layout.controls.count == defaults.count)
            precondition(Set(defaults).count == defaults.count)
            var profile = RhythmBindings(layout, saved: ["MouseL"])
            precondition(profile.keys == defaults)
            profile.assign(defaults[1], at: 0)
            precondition(profile.keys[1] == defaults[0])
            precondition(profile.mapping[defaults[0]] == defaults[1])
            profile.assign("KeyZ", at: defaults.count - 1)
            profile.assign("Key1", at: 0)
            precondition(profile.keys.first == defaults[1])
            let restored = RhythmBindings(layout, saved: profile.keys)
            precondition(restored.mapping[defaults.last!] == "KeyZ")
            var broken = profile.keys
            broken[0] = broken[1]
            precondition(RhythmBindings(layout, saved: broken).keys == defaults)
            broken[0] = "MouseL"
            precondition(RhythmBindings(layout, saved: broken).keys == defaults)
        }
        var axes = EncoderAxes()
        precondition(axes.turn(0, by: 0.25) == SIMD2(16384, 0))
        precondition(axes.turn(1, by: -0.25) == SIMD2(16384, -16384))
        precondition(axes.turn(0, by: 0.5) == SIMD2(-16384, -16384))
        precondition(axes.turn(0, by: -0.5) == SIMD2(16384, -16384))
        precondition(axes.turn(0, by: 1) == nil)
        precondition(axes.turn(0, by: .nan) == nil)
        precondition(axes.turn(1, by: 0.001) != nil)

        let bounds = CGRect(x: 0, y: 0, width: 800, height: 300)
        var air = AirTouches<Int>()
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x, y: y) }
        _ = air.begin(1, at: p(10, 250), in: bounds)
        precondition(air.state.wire == "S 80000000 00\n")
        _ = air.begin(2, at: p(10, 240), in: bounds)
        precondition(air.end(2, in: bounds).isEmpty)
        let slide = air.move(1, to: p(790, 241), in: bounds)
        precondition(slide.count == 15)
        for (i, state) in slide.enumerated() {
            precondition(state.held(i + 1) && !state.held(16))
        }
        _ = air.begin(2, at: p(10, 80), in: bounds)
        precondition(air.state.wire == "S 40000002 00\n")
        _ = air.move(1, to: p(790, 185), in: bounds)
        precondition(air.state.held(16) && !air.state.held(15) && air.state.held(0))
        _ = air.move(1, to: p(790, 80), in: bounds)
        precondition(air.state.beams == 63)
        _ = air.move(2, to: p(10, 20), in: bounds)
        _ = air.end(1, in: bounds)
        precondition(air.state.held(16) && !air.state.held(0))
        _ = air.move(2, to: p(10, 75), in: bounds)
        precondition(!air.state.held(16) && air.state.held(0))
        _ = air.end(2, in: bounds)
        precondition(air.state == SliderState())
        precondition(air.move(2, to: p(250, 250), in: bounds).isEmpty)
        print("Remapping, rotary axes, slider ownership and swipe tests passed")
    }
}
