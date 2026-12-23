package org.opencontroller.android;

enum Layout {
    FOUR("4K", "DFJK"),
    SEVEN("7K", "SDF JKL"),
    TAIKO("Taiko", "DFJK"),
    IIDX("IIDX", "SDF JKLQE"),
    SDVX("SDVX", "DFJKCMQEUO"),
    AIR("Air Bar", "ASDFGHJKQWERTYUI "),
    ORBIT("Orbit", ""),
    GAMEPAD("Gamepad", ""),
    TRACKPAD("Trackpad", ""),
    TABLET("Tablet", ""),
    MIDI("MIDI", "");

    enum Mode {
        KEYBOARD('1'), MIDI('1'), GAMEPAD('G'), TRACKPAD('2'), TABLET('2'), SLIDER('S'), ORBIT('T');
        final char protocol;
        Mode(char protocol) { this.protocol = protocol; }
    }

    final String title, defaults;
    Layout(String title, String defaults) {
        this.title = title;
        this.defaults = defaults;
    }

    boolean alternate() { return this == IIDX || this == SDVX || this == AIR; }
    boolean slide() { return !defaults.isEmpty() && this != AIR; }

    Mode mode(boolean alternate) {
        switch (this) {
            case MIDI: return Mode.MIDI;
            case TRACKPAD: return Mode.TRACKPAD;
            case TABLET: return Mode.TABLET;
            case GAMEPAD: return Mode.GAMEPAD;
            case ORBIT: return Mode.ORBIT;
            case IIDX: case SDVX: if (alternate) return Mode.GAMEPAD; break;
            case AIR: if (alternate) return Mode.SLIDER; break;
            default: break;
        }
        return Mode.KEYBOARD;
    }

    String control(int lane) {
        switch (this) {
            case TAIKO: return new String[]{"Left rim","Left head","Right head","Right rim"}[lane];
            case IIDX: return lane < 7 ? "Key " + (lane+1) : lane == 7 ? "Scratch ↺" : "Scratch ↻";
            case SDVX: return new String[]{"BT-A","BT-B","BT-C","BT-D","FX-L","FX-R",
                    "VOL-L ←","VOL-L →","VOL-R ←","VOL-R →"}[lane];
            case AIR: if (lane == 16) return "Air swipe"; break;
            default: break;
        }
        return "Lane " + (lane+1);
    }

    static final String CHOICES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ ";
    static String label(char key) { return key == ' ' ? "Space" : String.valueOf(key); }
    static String key(char key) { return key == ' ' ? "Space" : "Key" + key; }

    String validate(String keys) {
        if (keys.length() != defaults.length()) return defaults;
        for (int i = 0; i < keys.length(); i++) {
            char key = keys.charAt(i);
            if (CHOICES.indexOf(key) < 0 || keys.indexOf(key) != i) return defaults;
        }
        return keys;
    }

    static String assign(String keys, int lane, char key) {
        char[] map = keys.toCharArray();
        int other = keys.indexOf(key);
        if (other >= 0) map[other] = map[lane];
        map[lane] = key;
        return new String(map);
    }
}
