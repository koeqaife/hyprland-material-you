import QtQuick

Rectangle {
    id: card

    required property Look look
    property string title
    property string text
    property string label
    default property alias actions: row.data

    width: parent ? parent.width : 0
    height: Math.max(texts.height, row.height) + 24
    radius: 16
    color: look.surfaceContainer

    Column {
        id: texts
        anchors {
            left: parent.left
            right: row.left
            margins: 16
            verticalCenter: parent.verticalCenter
        }
        spacing: 2

        component Line: Text {
            width: texts.width
            visible: text
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: card.look.onSurfaceVariant
            font { family: card.look.font; pixelSize: 14 }
        }
        Line { text: card.label; font.pixelSize: 12 }
        Line { text: card.title; color: card.look.onSurface; font.pixelSize: 16 }
        Line { text: card.text; wrapMode: Text.Wrap; maximumLineCount: 3 }
    }
    Row {
        id: row
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        spacing: 6
    }
}
