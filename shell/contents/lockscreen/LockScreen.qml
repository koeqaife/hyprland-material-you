pragma ComponentBehavior: Bound

import QtCore
import QtQuick
import org.kde.plasma.private.battery
import org.kde.plasma.private.keyboardindicator as KeyboardIndicator
import org.kde.plasma.private.mpris as Mpris
import org.kde.plasma.private.sessions as Sessions
import org.kde.plasma.workspace.dbus as DBus
import org.kde.plasma.workspace.keyboardlayout as Keyboard
import "file:///usr/share/plasmayou/greeter"
import "last.js" as Last

Item {
    id: root

    // kscreenlocker looks for these
    property bool viewVisible: false

    property var items: []
    // pam only takes a password after it asked, and it makes us wait after a wrong one
    property string password
    property bool asked: false
    property string question: "Password"

    function onPrompt(text, secret) {
        asked = text !== "";
        if (asked) {
            question = text.replace(/:\s*$/, "");
            greeter.secret = Last.secret = secret;
        }
        if (asked && !password && greeter.busy)
            greeter.next(); // it wants more, like a code
        Qt.callLater(answer); // it isn't listening before this signal is done
    }
    function answer() {
        if (!asked || !password)
            return;
        asked = false;
        authenticator.respond(password);
        password = "";
    }

    function load() {
        DBus.SessionBus.asyncCall({
            service: "io.github.speenotpee.PlasmaYou",
            path: "/Greeter",
            iface: "io.github.speenotpee.PlasmaYou.Greeter",
            member: "Notifications"
        }, reply => {
            const data = JSON.parse(reply.value);
            items = data.items;
            greeter.news = data.new;
        }, error => {});
    }

    implicitWidth: 800
    implicitHeight: 600
    Component.onCompleted: {
        load();
        // faces and tokens have no place on this one
        authenticator.authenticator = 0;
        // a monitor can show up late, when pam already let us in without a password
        if (authenticator.unlocked && !authenticator.hadPrompt) {
            greeter.needsPassword = false;
            return;
        }
        authenticator.startAuthenticating();
        // or after the question. pam keeps the ones that were answered too
        onPrompt(Last.secret ? authenticator.promptForSecret : authenticator.prompt, Last.secret);
    }

    // pam isn't ready at first, and it gives up after a while
    Timer {
        interval: 1000
        running: root.viewVisible && !authenticator.unlocked
        repeat: true
        onTriggered: authenticator.startAuthenticating()
    }

    Connections {
        target: authenticator
        function onSucceeded() {
            authenticator.stopAuthenticating();
            if (authenticator.hadPrompt)
                Qt.quit();
            else
                greeter.needsPassword = false;
        }
        function onFailed(kind) {
            if (kind !== 0) // a finger, it can just try again
                return;
            root.asked = false;
            greeter.secret = Last.secret = true; // the password comes next, and people don't wait for the question
            greeter.reject();
            authenticator.startAuthenticating();
        }
        function onPromptChanged() {
            root.onPrompt(authenticator.prompt, false);
        }
        function onPromptForSecretChanged() {
            root.onPrompt(authenticator.promptForSecret, true);
        }
    }

    // or someone else could press enter on it later
    Sessions.SessionManagement {
        onAboutToSuspend: greeter.clear()
    }

    DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "io.github.speenotpee.PlasmaYou"
        path: "/Greeter"
        iface: "io.github.speenotpee.PlasmaYou.Greeter"
        function dbusChanged() {
            root.load();
        }
    }

    BatteryControlModel {
        id: battery
    }
    Keyboard.KeyboardLayout {
        id: keyboard
    }
    KeyboardIndicator.KeyState {
        id: capsLock
        key: Qt.Key_CapsLock
    }

    Greeter {
        id: greeter

        anchors.fill: parent
        focus: true
        folder: StandardPaths.writableLocation(StandardPaths.GenericCacheLocation) + "/plasmayou/greeter"
        layout: keyboard.layoutsList.length > 1 ? keyboard.layoutsList[keyboard.layout].longName : ""
        battery: battery.hasInternalBatteries ? battery.percent : -1
        charging: battery.pluggedIn
        message: [
            capsLock.locked ? "Caps Lock is on" : "",
            authenticator.infoMessage,
            authenticator.errorMessage
        ].filter(Boolean).join(" • ")
        prompt: root.question
        expanded: (players.count > 0 && !!players.itemAt(0)?.active) || root.items.length > 0

        onSubmit: text => {
            if (!needsPassword) {
                Qt.quit();
                return;
            }
            busy = true;
            root.password = text;
            root.answer();
        }

        Repeater {
            id: players
            model: greeter.look.media ? multiplexer : null

            Card {
                id: player

                required property var model
                // one that's open but stopped can be in the model too
                readonly property bool active: model.playbackStatus > Mpris.PlaybackStatus.Stopped

                look: greeter.look
                visible: active
                label: model.identity
                title: model.track
                text: model.artist

                Pill {
                    look: greeter.look
                    icon: "skip_previous"
                    Accessible.name: "Previous track"
                    visible: player.model.canGoPrevious
                    onClicked: player.model.container.Previous()
                }
                Pill {
                    look: greeter.look
                    filled: true
                    icon: player.model.playbackStatus === Mpris.PlaybackStatus.Playing ? "pause" : "play_arrow"
                    Accessible.name: "Play or pause"
                    onClicked: player.model.container.PlayPause()
                }
                Pill {
                    look: greeter.look
                    icon: "skip_next"
                    Accessible.name: "Next track"
                    visible: player.model.canGoNext
                    onClicked: player.model.container.Next()
                }
            }
        }
        Repeater {
            model: root.items

            Card {
                required property var modelData

                look: greeter.look
                label: modelData.app
                title: modelData.summary
                text: modelData.body
            }
        }
    }

    Mpris.MultiplexerModel {
        id: multiplexer
    }
}
