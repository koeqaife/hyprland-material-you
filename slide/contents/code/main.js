// hyprland slides the bar and the popups in from the edge of the screen. kwin only does that for windows that ask for it,
// and gtk can't

"use strict";

function slide(window, end) {
    // the shell's are the only python windows that say they're a dock
    if (!window.dock || !window.windowClass.startsWith("python") || effects.hasActiveFullScreenEffect) {
        return;
    }
    // from the side it's on. what's in the middle comes from the top
    const geometry = window.geometry, screen = window.screen.geometry;
    const side = Math.sign(Math.trunc(geometry.x + geometry.width / 2 - screen.x - screen.width / 2));
    const outside = { value1: side * geometry.width, value2: side ? 0 : -geometry.height };

    window.setData(Effect.WindowForceBlurRole, true);
    animate({
        window: window,
        duration: animationTime(300),
        curve: end == "from" ? QEasingCurve.OutExpo : QEasingCurve.InCubic,
        animations: [
            { type: Effect.Translation, [end]: outside },
            { type: Effect.Opacity, [end]: 0 },
            // keeps it off the monitor next door
            { type: Effect.Clip, from: 1, to: 1 },
        ],
    });
}

effects.windowAdded.connect(window => slide(window, "from"));
effects.windowClosed.connect(window => slide(window, "to"));
effect.animationEnded.connect(window => window.setData(Effect.WindowForceBlurRole, null));
