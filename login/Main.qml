pragma ComponentBehavior: Bound

import QtQuick
import "file:///usr/share/plasmayou/greeter"

Rectangle {
    id: root

    property int userIndex: userModel.lastIndex
    property int sessionIndex: sessionModel.lastIndex
    property string failure

    // sddm doesn't list everyone, so after the last one comes somebody who types their name
    readonly property bool other: userIndex >= users.count
    property string typedName
    readonly property bool asksName: other && !typedName
    readonly property string userName: other ? typedName : users.get(userIndex)

    // these models only talk to views
    component Names: Repeater {
        delegate: Item {
            required property string name
        }
        function get(index) {
            return count ? itemAt(index)?.name ?? "" : ""; // count makes bindings notice
        }
    }
    Names { id: users; model: userModel }
    Names { id: sessions; model: sessionModel }

    width: 1920
    height: 1080
    color: "#131318"
    Component.onCompleted: showGreeter()

    Connections {
        target: sddm
        function onLoginFailed() {
            if (!root.failure)
                root.failure = root.other ? "Wrong name or password" : "Wrong password";
            loader.item.greeter.reject();
            root.typedName = "";
        }
        function onInformationMessage(message) {
            if (message !== "Authentication failure") // pam's words for a wrong password
                root.failure += (root.failure ? " " : "") + message;
        }
    }

    // a new one for each user, everybody has their own wallpaper
    function showGreeter() {
        loader.active = false;
        loader.active = true;
    }
    function nextUser() {
        userIndex = (userIndex + 1) % (users.count + 1);
        typedName = "";
        failure = "";
        showGreeter();
    }

    Loader {
        id: loader
        anchors.fill: parent
        focus: true
        active: false
        sourceComponent: FocusScope {
            property alias greeter: greeter

            focus: true
            Keys.forwardTo: [greeter] // typing works while a button has the focus

            Greeter {
                id: greeter
                anchors.fill: parent
                focus: true
                // login-look puts it there. whoever types their name gets the default one
                folder: "file:///var/lib/plasmayou/" + encodeURIComponent(users.get(root.userIndex))
                button: root.other ? "Log in" : "Log in as " + root.userName
                prompt: root.asksName ? "User name" : "Password"
                secret: !root.asksName
                takesEmpty: !root.asksName
                layout: keyboard.layouts.length > 1 ? keyboard.layouts[keyboard.currentLayout].longName : ""
                message: [keyboard.capsLock ? "Caps Lock is on" : "", root.failure].filter(Boolean).join(" • ")
                onSubmit: text => {
                    if (root.asksName) {
                        root.typedName = text;
                        next();
                        return;
                    }
                    busy = true;
                    root.failure = "";
                    sddm.login(root.userName, text, root.sessionIndex);
                }
            }

            Row {
                anchors { right: parent.right; top: parent.top; margins: 32 }
                spacing: 8

                Pill {
                    look: greeter.look
                    visible: users.count > 0 || root.typedName
                    icon: "person"
                    text: root.userName || "Someone else"
                    onClicked: root.nextUser()
                }
                Pill {
                    look: greeter.look
                    visible: sessions.count > 1
                    icon: "desktop_windows"
                    text: sessions.get(root.sessionIndex)
                    onClicked: root.sessionIndex = (root.sessionIndex + 1) % sessions.count
                }
                Pill {
                    look: greeter.look
                    visible: sddm.canSuspend
                    icon: "bedtime"
                    Accessible.name: "Sleep"
                    onClicked: sddm.suspend()
                }
                Pill {
                    look: greeter.look
                    visible: sddm.canReboot
                    icon: "restart_alt"
                    Accessible.name: "Restart"
                    onClicked: sddm.reboot()
                }
                Pill {
                    look: greeter.look
                    visible: sddm.canPowerOff
                    icon: "power_settings_new"
                    Accessible.name: "Shut down"
                    onClicked: sddm.powerOff()
                }
            }
        }
    }
}
