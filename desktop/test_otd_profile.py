import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from display_area import DisplayArea
from otd_profile import load_profiles, preview
from tablet_filters import TabletFilter, TabletSettings


def plugin(path, **values):
    return {"Path": path, "Enable": True,
            "Settings": [{"Property": k, "Value": v} for k, v in values.items()]}


class ImportTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "settings.json"
        self.screen = (1920, 1080)
        self.mapping = {"AbsoluteModeSettings": {
            "Display": {"Width": 1000.0, "Height": 500.0, "X": 600, "Y": 450},
            "Tablet": {"Width": 100, "Height": 50, "Rotation": 180}}}

    def test_multiple_profiles_and_single_export(self):
        rate = {"Filters": [plugin("TemporalResampler", Frequency=1000.0)]}
        self.path.write_text(json.dumps({"Profiles": [self.mapping, rate]}), encoding="utf-8-sig")
        first, second = load_profiles(self.path)
        self.assertEqual(preview(first, self.screen).area, DisplayArea(self.screen, 100, 200, 1000, 500))
        self.assertEqual(preview(second, self.screen).rate, 1000)
        self.path.write_text(json.dumps(rate), encoding="utf-8")
        self.assertEqual(load_profiles(self.path), [rate])

    def test_secondary_display_requires_explicit_fit(self):
        self.mapping["AbsoluteModeSettings"]["Display"]["X"] = 3500
        pending = preview(self.mapping, self.screen)
        self.assertTrue(pending.fitted)
        self.assertEqual(pending.area, DisplayArea(self.screen, 0, 60, 1920, 960))

    def test_disabled_filters_and_unrelated_frequency_are_ignored(self):
        self.mapping["Filters"] = [dict(plugin("TemporalResampler", Frequency=144), Enable=False),
                                   plugin("OtherPlugin", Frequency=240)]
        self.assertIsNone(preview(self.mapping, self.screen).rate)

    def test_imported_radial_distances_use_the_profile_coordinate_space(self):
        for space, factor in (("TabletSpace", 1), ("ScreenSpace", 10)):
            self.mapping["Filters"] = [plugin("RadialFollow.RadialFollowSmoothing" + space,
                                              OuterRadius=factor, InnerRadius=0.5 * factor, SmoothingCoefficient=0.5)]
            result = preview(self.mapping, self.screen)
            events = []
            smoothing = TabletFilter(TabletSettings(smoothing=result.radial), lambda *event: events.append(event))
            smoothing.move(0, 0)
            smoothing.move(20, 0)
            smoothing.move(500, 0)
            smoothing.move(400, 500)
            self.assertEqual(events, [("A", 0, 0), ("A", 400, 0), ("A", 400, 300)])

    def test_bad_imports_leave_no_partial_result(self):
        for raw in (b"{}", b'{"Profiles":[]}', b'{"Filters":[],"Filters":[]}', b"x" * 1048577, b"\xff"):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                load_profiles(self.path)
        for value in (-1, 150.5, True, 1001, float("inf"), float("nan"), "144"):
            self.mapping["Filters"] = [plugin("TemporalResampler", Frequency=value)]
            with self.assertRaises(ValueError):
                preview(self.mapping, self.screen)
