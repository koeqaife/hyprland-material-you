import QtQuick

Rectangle {
    id: pill

    required property Look look
    property string icon
    property string text
    property bool filled: false
    readonly property color foreground: filled ? look.onPrimary : look.onSurface
    signal clicked()

    implicitWidth: row.width + (text ? 36 : 20)
    implicitHeight: 42
    radius: height / 2
    color: filled ? look.primary : look.surfaceContainerHigh
    activeFocusOnTab: true
    border { width: activeFocus ? 2 : 0; color: look.onSurface }

    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    Keys.onSpacePressed: clicked()

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: pill.foreground
        opacity: mouse.pressed ? 0.16 : mouse.containsMouse ? 0.08 : 0
        Behavior on opacity { NumberAnimation { duration: 150 } }
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            visible: text
            text: pill.icon
            color: pill.foreground
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: text
            text: pill.text
            textFormat: Text.PlainText
            color: pill.foreground
            font { family: pill.look.font; pixelSize: 16 }
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: pill.clicked()
    }
}
