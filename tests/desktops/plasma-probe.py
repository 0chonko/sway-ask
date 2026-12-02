import os
from pathlib import Path
import subprocess

import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib


class Probe(dbus.service.Object):
    @dbus.service.method("org.swayask.Lab")
    def Open(self):
        subprocess.Popen([Path.home() / ".local/bin/sway-ask"])

    @dbus.service.method("org.swayask.Lab", in_signature="s")
    def State(self, state):
        temporary = runtime / "panel.tmp"
        temporary.write_text(state)
        temporary.replace(runtime / "panel.json")


DBusGMainLoop(set_as_default=True)
probe = Probe(dbus.service.BusName("org.swayask.Lab", dbus.SessionBus()), "/Lab")
runtime = Path(os.environ["XDG_RUNTIME_DIR"])
(runtime / "bus").write_text(os.environ["DBUS_SESSION_BUS_ADDRESS"])
GLib.MainLoop().run()
