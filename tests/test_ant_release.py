"""A antena ANT+ liberta-se ao fechar (no Windows, com o WinUSB, só se pode abrir uma vez: sem
isto, «Procurar ANT+» depois da ligação automática dava «[Errno 13] Access denied»), e o erro da
USB explica-se em português — outro programa no Windows, a regra udev no Linux, o Zadig."""
from __future__ import annotations

import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from perennia.io import ant  # noqa: E402


class USBError(IOError):
    def __init__(self, msg, errno=None):
        super().__init__(errno, msg)
        self.errno = errno
        self.strerror = msg

    def __str__(self):
        return f"[Errno {self.errno}] {self.strerror}" if self.errno else self.strerror


class USBTimeoutError(USBError):
    pass


class FakeEp:
    def __init__(self, address):
        self.bEndpointAddress = address
        self.written = []

    def write(self, data, timeout=None):
        self.written.append(bytes(data))

    def read(self, n, timeout=None):
        time.sleep(0.01)
        raise USBTimeoutError("Operation timed out", 110)


class FakeDev:
    """Uma antena como no Windows: um só «dono» de cada vez, até ser libertada."""
    idVendor, idProduct = ant.ANT_VID, ant.ANT_PIDS[0]

    def __init__(self, bus):
        self.bus = bus
        self.eps = [FakeEp(0x01), FakeEp(0x81)]

    def set_configuration(self):
        self.bus.claim(self)

    def get_active_configuration(self):
        self.bus.claim(self)
        return {(0, 0): self.eps}


class FakeBus:
    def __init__(self):
        self.owner = None              # o objeto que tem a antena aberta
        self.disposed = []
        self.held_elsewhere = False    # outro programa tem a antena

    def claim(self, dev):
        if self.held_elsewhere or (self.owner is not None and self.owner is not dev):
            raise USBError("Access denied (insufficient permissions)", 13)
        self.owner = dev

    def find(self, **kw):
        return FakeDev(self)            # cada procura dá um objeto novo (como a pyusb)


def fake_usb(bus: FakeBus) -> dict:
    core = types.ModuleType("usb.core")
    core.find = lambda **kw: bus.find(**kw)
    core.USBError = USBError
    core.USBTimeoutError = USBTimeoutError
    core.NoBackendError = type("NoBackendError", (Exception,), {})
    util = types.ModuleType("usb.util")
    util.ENDPOINT_OUT, util.ENDPOINT_IN = 0x00, 0x80
    util.endpoint_direction = lambda addr: addr & 0x80

    def find_descriptor(intf, custom_match):
        return next((e for e in intf if custom_match(e)), None)

    def dispose_resources(dev):
        bus.disposed.append(dev)
        if bus.owner is dev:
            bus.owner = None
    util.find_descriptor = find_descriptor
    util.dispose_resources = dispose_resources
    pkg = types.ModuleType("usb")
    pkg.core, pkg.util = core, util
    return {"usb": pkg, "usb.core": core, "usb.util": util}


class TestStickIsReleased(unittest.TestCase):
    def setUp(self):
        self.bus = FakeBus()
        self.events = []
        p1 = mock.patch.dict(sys.modules, fake_usb(self.bus))
        p2 = mock.patch.object(ant, "time", types.SimpleNamespace(
            sleep=lambda s: None, monotonic=time.monotonic))
        p3 = mock.patch.object(ant, "_backend", lambda: None)
        for p in (p1, p2, p3):
            p.start()
            self.addCleanup(p.stop)

    def stick(self):
        return ant.AntStick(on_event=lambda k, d: self.events.append((k, d)))

    def test_close_releases_so_a_new_scan_can_open_it(self):
        first = self.stick()
        self.assertTrue(first.open())
        dev = first.dev
        first.close()
        self.assertIn(dev, self.bus.disposed)                 # devolvida ao sistema
        self.assertIsNone(first.dev)
        second = self.stick()
        self.assertTrue(second.open())                        # antes: «Access denied»
        second.close()

    def test_without_closing_the_second_open_is_refused(self):
        first = self.stick()
        self.assertTrue(first.open())
        second = self.stick()
        with mock.patch.object(ant.sys, "platform", "win32"):
            self.assertFalse(second.open())                   # (é o que o Windows faz)
        self.assertIn("outro programa", second.last_error)
        self.assertIsNone(second.dev)
        first.close()

    def test_held_by_another_program_is_explained(self):
        self.bus.held_elsewhere = True
        with mock.patch.object(ant.sys, "platform", "win32"):
            st = self.stick()
            self.assertFalse(st.open())
            msg = ant.diagnose()
        self.assertIn("outro programa", st.last_error)
        self.assertIn("Errno 13", st.last_error)              # o erro verdadeiro, também
        self.assertTrue(any("outro programa" in d.get("error", "") for k, d in self.events
                            if k == "ant_error"))
        self.assertIn("outro programa", msg)
        self.assertNotIn("Zadig", msg)                         # não é o driver

    def test_close_is_safe_twice_and_without_opening(self):
        st = self.stick()
        st.close()
        self.assertTrue(st.open())
        st.close()
        st.close()


class TestExplainUsbError(unittest.TestCase):
    def test_access_denied_depends_on_the_system(self):
        e = USBError("Access denied (insufficient permissions)", 13)
        self.assertIn("outro programa", ant.explain_usb_error(e, "win32"))
        self.assertIn("outro programa", ant.explain_usb_error(e, "darwin"))
        self.assertIn("udev", ant.explain_usb_error(e, "linux"))

    def test_wrong_driver_points_to_zadig(self):
        e = NotImplementedError("Operation not supported or unimplemented on this platform")
        self.assertIn("Zadig", ant.explain_usb_error(e, "win32"))

    def test_busy_and_unknown(self):
        self.assertIn("ocupada", ant.explain_usb_error(USBError("Resource busy", 16), "win32"))
        self.assertIn("Errno 5", ant.explain_usb_error(USBError("Input/Output Error", 5)))


if __name__ == "__main__":
    unittest.main()
