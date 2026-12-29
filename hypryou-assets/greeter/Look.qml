import QtCore
import QtQuick

// colors and options of one user, services/greeter.py writes them
QtObject {
    required property string folder

    // no properties in it on purpose, Settings would write those back
    readonly property Settings file: Settings {
        location: folder + "/style.ini"
    }

    // the bindings can be faster than the file
    property bool loaded: false
    Component.onCompleted: loaded = true
    function get(key, fallback) {
        return loaded ? file.value(key, fallback) : fallback;
    }

    readonly property color primary: get("primary", "#bec2ff")
    readonly property color onPrimary: get("onPrimary", "#272b60")
    readonly property color background: get("background", "#131318")
    readonly property color surfaceContainer: get("surfaceContainer", "#1f1f25")
    readonly property color surfaceContainerHigh: get("surfaceContainerHigh", "#2a292f")
    readonly property color onSurface: get("onSurface", "#e4e1e9")
    readonly property color onSurfaceVariant: get("onSurfaceVariant", "#c7c5d0")
    readonly property color error: get("error", "#ffb4ab")

    readonly property bool clock24: Number(get("clock24", 1))
    readonly property bool alwaysReveal: Number(get("alwaysReveal", 0))
    readonly property bool media: Number(get("media", 1))

    readonly property string font: "Google Sans"
}
