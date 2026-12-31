// tells the shell what kwin is doing. services/kwin.py fills in @SHELL@ and loads this

const timer = new QTimer();
timer.singleShot = true;
timer.interval = 20;

function describe(w) {
    return {
        id: w.internalId.toString(),
        title: w.caption,
        app: w.desktopFileName || w.resourceClass,
        pid: w.pid,
        x: Math.round(w.x),
        y: Math.round(w.y),
        desktops: w.desktops.map(d => d.x11DesktopNumber), // empty means all of them
        screen: w.output ? w.output.name : "",
        fullscreen: w.fullScreen,
        maximized: w.maximizeMode === 3, // in both directions
        minimized: w.minimized,
    };
}

timer.timeout.connect(() => {
    callDBus("@SHELL@", "/KWin", "io.github.speenotpee.PlasmaYou.KWin", "Update", JSON.stringify({
        // bottom to top. our own bar and popups are layer windows, those skip the taskbar
        windows: workspace.stackingOrder
            .filter(w => !w.deleted && !w.skipTaskbar && (w.normalWindow || w.dialog))
            .map(describe),
        // the main one first
        screens: workspace.screenOrder.map(s => ({
            name: s.name,
            desktop: workspace.currentDesktopForScreen(s).x11DesktopNumber,
        })),
    }));
});

// starting it again would reset it, and some windows change their title all the time
const changed = () => timer.active || timer.start();

function watch(w) {
    for (const name of ["captionChanged", "desktopsChanged", "outputChanged", "fullScreenChanged",
                        "maximizedChanged", "minimizedChanged", "stackingOrderChanged", "skipTaskbarChanged", "desktopFileNameChanged"]) {
        if (w[name]) w[name].connect(changed);
    }
}

workspace.windowList().forEach(watch);
workspace.windowAdded.connect(w => { watch(w); changed(); });
workspace.windowRemoved.connect(changed);
workspace.windowActivated.connect(changed);
workspace.currentDesktopChanged.connect(changed);
workspace.desktopsChanged.connect(changed);
workspace.screensChanged.connect(changed);
workspace.screenOrderChanged.connect(changed);
changed();
