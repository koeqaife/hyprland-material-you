import QtQuick

// what the lock screen and the login screen have in common
FocusScope {
    id: root

    required property string folder // with the look of the user
    property string layout // of the keyboard, empty when there's just one
    property int battery: -1
    property bool charging: false
    property int news: 0
    property bool busy: false
    property string message
    property string button: "Unlock"
    property string prompt: "Password"
    property bool secret: true // what gets typed
    property bool needsPassword: true
    property bool takesEmpty: false // some accounts have no password, and enter can start the fingerprint reader
    property bool expanded: false // there are cards, so the clock makes room
    default property alias cards: cardColumn.data
    readonly property Look look: Look { folder: root.folder }

    readonly property bool alwaysReveal: look.alwaysReveal && needsPassword
    property bool revealed: false
    property bool wrong: false
    property date now: new Date()

    signal submit(string text)

    // it wants something else now
    function next() {
        busy = false;
        field.clear();
        field.forceActiveFocus();
    }
    function reject() {
        revealed = true; // esc could have hidden it in the meantime
        next();
        wrong = true;
        shake.restart();
    }
    function reveal() {
        if (!needsPassword) {
            submit("");
            return;
        }
        revealed = true;
        field.forceActiveFocus();
    }
    function clear() {
        field.clear();
        wrong = false;
        revealed = alwaysReveal;
        (revealed ? field : unlock).forceActiveFocus();
    }

    onRevealedChanged: if (revealed) field.forceActiveFocus()
    onNeedsPasswordChanged: clear()
    onAlwaysRevealChanged: clear() // the look can be slower than this
    Component.onCompleted: clear()

    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape) {
            clear();
        } else if (event.text.trim() && needsPassword && !busy && !field.activeFocus) {
            // just start typing
            reveal();
            if (event.text >= " " && event.text !== "\x7f") // backspace and delete are text too
                field.insert(field.length, event.text);
        } else {
            return;
        }
        event.accepted = true;
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    Rectangle {
        anchors.fill: parent
        color: root.look.background
    }
    Image {
        anchors.fill: parent
        source: root.look.folder + "/wallpaper"
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(root.width * Screen.devicePixelRatio, root.height * Screen.devicePixelRatio)
        cache: false
        asynchronous: true
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 300 } }
    }
    Rectangle {
        anchors.fill: parent
        color: root.look.background
        opacity: 0.5
    }

    component Info: Row {
        property alias icon: infoIcon.text
        property alias text: infoText.text
        spacing: 6
        Icon {
            id: infoIcon
            color: root.look.onSurface
        }
        Text {
            id: infoText
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            color: root.look.onSurface
            font { family: root.look.font; pixelSize: 18 }
        }
    }

    Column {
        x: 40
        y: 40
        spacing: 4

        Info {
            icon: "calendar_today"
            text: root.now.toLocaleDateString(Qt.locale(), Locale.LongFormat)
        }
        Info {
            visible: root.layout
            icon: "keyboard"
            text: root.layout
        }
        Info {
            visible: root.battery >= 0
            icon: root.charging ? "battery_charging_full" : "battery_full"
            text: root.battery + "%"
        }
        Info {
            visible: root.news > 0
            icon: "notifications"
            text: root.news + " new notification" + (root.news === 1 ? "" : "s")
        }
    }

    Text {
        id: clock

        // hh only stops at 12 when there's an AP too
        readonly property string time: Qt.formatTime(root.now, root.look.clock24 ? "HH:mm" : "hh:mm AP")
        readonly property int size: Math.min(root.width, root.height) * 0.2

        anchors.horizontalCenter: parent.horizontalCenter
        y: root.expanded ? 40 : (root.height - height) / 2
        text: root.expanded ? time : time.slice(0, 5).replace(":", "\n")
        color: root.look.primary
        horizontalAlignment: Text.AlignHCenter
        lineHeight: 0.8
        font {
            family: root.look.font
            pixelSize: root.expanded ? size / 2 : size
            features: { "tnum": 1 }
        }
        Accessible.name: time
    }

    Flickable {
        anchors {
            top: clock.bottom
            bottom: pill.top
            margins: 24
            horizontalCenter: parent.horizontalCenter
        }
        width: Math.min(480, root.width - 48)
        contentHeight: cardColumn.height
        clip: true
        visible: root.expanded

        Column {
            id: cardColumn
            width: parent.width
            spacing: 12
        }
    }

    Rectangle {
        id: pill

        property real offset: 0

        anchors {
            bottom: parent.bottom
            bottomMargin: 80
            horizontalCenter: parent.horizontalCenter
            horizontalCenterOffset: offset
        }
        width: (root.revealed ? 260 : unlock.width) + 16
        height: 58
        radius: root.revealed ? 16 : height / 2
        color: root.look.background
        Behavior on width { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
        Behavior on radius { NumberAnimation { duration: 250 } }

        SequentialAnimation {
            id: shake
            NumberAnimation { target: pill; property: "offset"; to: 12; duration: 60 }
            NumberAnimation { target: pill; property: "offset"; to: -10; duration: 90 }
            NumberAnimation { target: pill; property: "offset"; to: 0; duration: 90 }
        }

        Pill {
            id: unlock
            anchors.centerIn: parent
            look: root.look
            visible: !root.revealed
            focus: !root.revealed
            filled: true
            icon: "lock"
            text: root.button
            onClicked: root.reveal()
        }

        Rectangle {
            anchors { fill: parent; margins: 8 }
            visible: root.revealed
            radius: 10
            color: root.look.surfaceContainerHigh
            border { width: root.wrong ? 2 : 0; color: root.look.error }

            Text {
                anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
                visible: !field.text
                text: root.busy ? "Checking..." : root.wrong && root.secret ? "Try again" : root.prompt
                color: root.look.onSurfaceVariant
                font { family: root.look.font; pixelSize: 16 }
            }
            TextInput {
                id: field
                anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
                verticalAlignment: TextInput.AlignVCenter
                clip: true
                focus: root.revealed
                readOnly: root.busy
                echoMode: root.secret ? TextInput.Password : TextInput.Normal
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
                color: root.look.onSurface
                selectionColor: root.look.primary
                selectedTextColor: root.look.onPrimary
                font { family: root.look.font; pixelSize: 16 }
                onTextEdited: root.wrong = false
                onAccepted: if ((text || root.takesEmpty) && !root.busy) root.submit(text)
                Accessible.role: Accessible.EditableText
                Accessible.name: root.prompt
                Accessible.passwordEdit: root.secret
            }
        }
    }

    Text {
        anchors {
            top: pill.bottom
            topMargin: 12
            horizontalCenter: parent.horizontalCenter
        }
        width: Math.min(implicitWidth, root.width - 48)
        text: root.message
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        color: root.look.onSurface
        font { family: root.look.font; pixelSize: 14 }
    }
}
