import gi
from ctypes import CDLL
import os

# GTK would wait for the portal, to ask it for the theme, icons and fonts. At
# login that one only answers after powerdevil, and some monitors make that
# take seconds. follow_gsettings() gets the same from where the portal does
GDK_DEBUG = os.environ.get("GDK_DEBUG", "")
os.environ["GDK_DEBUG"] = f"{GDK_DEBUG} no-portals".strip()

CDLL('libgtk4-layer-shell.so')

gi.require_version('Gtk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
gi.require_version('NM', '1.0')
gi.require_version('AstalBluetooth', '0.1')
gi.require_version('AstalWp', '0.1')
