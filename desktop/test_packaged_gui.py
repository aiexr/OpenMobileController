from types import SimpleNamespace
from unittest import TestCase

from packaged_gui import check_packaged_window


class Widget:
    def __init__(self, *children):
        self.children = children

    def winfo_children(self):
        return self.children


class Button(Widget):
    def __init__(self, text, *, disabled=False):
        super().__init__()
        self.text = text
        self.disabled = disabled

    def cget(self, key):
        assert key == "text"
        return self.text

    def instate(self, states):
        assert states == ("disabled",)
        return self.disabled


class ModePicker(Widget):
    def __init__(self, modes, play, *, mode="Follow iPhone"):
        super().__init__()
        self.modes = modes
        self.mode = mode
        self.play = play

    def cget(self, key):
        assert key == "values"
        return self.modes

    def get(self):
        return self.mode

    def set(self, mode):
        self.mode = mode

    def event_generate(self, event):
        assert event == "<<ComboboxSelected>>"
        assert self.mode == "Keyboard"
        self.play.text = "Enable Keyboard"
        self.play.disabled = False


class Window(Widget):
    tk = SimpleNamespace(splitlist=tuple)

    def update(self):
        pass


def fixture(modes, *, mode="Follow iPhone", live_enabled=False):
    play = Button("Preview only", disabled=not live_enabled)
    picker = ModePicker(modes, play, mode=mode)
    return Window(Widget(picker), Widget(Button("Test Input"), Button("Try without a phone"), play)), picker


class PackageAcceptanceTests(TestCase):
    windows = ("Follow iPhone", "Keyboard", "Trackpad", "Tablet", "MIDI", "Gamepad", "Air Bar")
    linux = ("Follow iPhone", "Keyboard", "Trackpad", "Gamepad")

    def check(self, root, host):
        check_packaged_window(root, SimpleNamespace(Combobox=ModePicker, Button=Button), host)

    def test_distinguishes_windows_and_linux_and_keeps_explicit_keyboard(self):
        for host, modes in (("Windows", self.windows), ("Linux", self.linux)):
            with self.subTest(host=host):
                root, picker = fixture(modes)
                self.check(root, host)
                self.assertEqual(picker.get(), "Keyboard")

    def test_rejects_legacy_wrong_platform_and_live_auto_packages(self):
        for root in (
            fixture(self.windows[1:], mode="Keyboard")[0],
            fixture(self.linux)[0],
        ):
            with self.assertRaisesRegex(RuntimeError, "wrong modes"):
                self.check(root, "Windows")
        root, _ = fixture(self.windows, live_enabled=True)
        with self.assertRaisesRegex(RuntimeError, "Test Input only"):
            self.check(root, "Windows")
