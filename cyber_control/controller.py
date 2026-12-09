"""Device access on a worker thread, plug/unplug detection and state for the UI."""

from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from . import device, permissions
from .device import BluetoothMouse, DeviceBusy, DeviceError, DeviceNotFound, PermissionDenied


class Controller(QObject):
    # kind: ok, notfound, denied, bluetooth, offline, busy, error
    stateChanged = pyqtSignal(object, str, str)
    operationDone = pyqtSignal(bool, str)
    busyChanged = pyqtSignal(bool)
    permissionDone = pyqtSignal(bool, str)
    _finished = pyqtSignal(object, bool)

    def __init__(self, opener=None, mock_fix=None):
        super().__init__()
        self._opener = opener or device.open_mouse
        self._mock = opener is not None
        self._mock_fix = mock_fix
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.state = None
        self.kind = "detecting"
        self.detail = ""
        self.busy = False
        self.fix_tried = False
        self._signature = None
        self._finished.connect(self._on_finished)
        self.permissionDone.connect(self._after_fix)
        self.fast = QTimer(self)
        self.fast.timeout.connect(self._watch)
        self.slow = QTimer(self)
        self.slow.timeout.connect(self._periodic)

    def start(self):
        self.refresh()
        self.fast.start(1000)
        self.slow.start(6000)

    def stop(self):
        self.fast.stop()
        self.slow.stop()
        self.executor.shutdown(wait=False, cancel_futures=True)

    # plug / unplug detection: cheap sysfs fingerprint every second
    def _watch(self):
        if self._mock:
            return
        signature = device.hidraw_signature()
        if signature != self._signature:
            self._signature = signature
            self.refresh()

    def _periodic(self):
        if not self.busy and (self.kind != "ok" or self.state is not None):
            self.refresh(background=True)

    def refresh(self, background=False):
        self._submit(None, background)

    def run(self, operation):
        self._submit(operation, False)

    def _submit(self, operation, background):
        if self.busy:
            return
        self.busy = True
        self.busyChanged.emit(True)
        future = self.executor.submit(self._work, operation)
        future.add_done_callback(lambda f: self._finished.emit(f, operation is not None))

    def _work(self, operation):
        with self._opener() as mouse:
            if isinstance(mouse, BluetoothMouse) or getattr(mouse, "connection", "") == "bluetooth":
                if operation is not None:
                    raise DeviceError(device.BLUETOOTH_READ_ONLY)
                return mouse.state(), "bluetooth", ""
            if operation is not None:
                operation(mouse)
            state = mouse.state()
        if not state.online:
            return state, "offline", ""
        return state, "ok", ""

    def _on_finished(self, future, was_operation):
        ok_message = None
        try:
            state, kind, detail = future.result()
            if was_operation:
                ok_message = (True, "")
        except DeviceNotFound:
            state, kind, detail = None, "notfound", ""
        except PermissionDenied as error:
            state, kind, detail = None, "denied", str(error.node)
        except DeviceBusy:
            state, kind, detail = self.state, "busy", ""
            if was_operation:
                ok_message = (False, "busy")
        except (DeviceError, OSError) as error:
            state, kind, detail = (self.state if was_operation else None), (
                self.kind if was_operation else "error"), str(error)
            if was_operation:
                ok_message = (False, str(error))
        except Exception as error:  # never let an exception escape a Qt slot
            state, kind, detail = self.state, "error", str(error)
            if was_operation:
                ok_message = (False, str(error))
        self.busy = False
        self.busyChanged.emit(False)
        if kind == "busy":
            kind, detail = self.kind, self.detail
            state = self.state
        changed = (state != self.state) or (kind != self.kind) or (detail != self.detail)
        self.state, self.kind, self.detail = state, kind, detail
        if kind != "denied":
            self.fix_tried = False if kind == "ok" else self.fix_tried
        if changed or was_operation:
            self.stateChanged.emit(state, kind, detail)
        if ok_message is not None:
            self.operationDone.emit(*ok_message)

    def _after_fix(self, ok, detail):
        QTimer.singleShot(0 if self._mock else 1500, self.refresh)

    def fix_permissions(self, open_to_all=False):
        self.fix_tried = True
        if self._mock:
            if self._mock_fix:
                self._mock_fix()
            self.permissionDone.emit(True, "")
            return

        def job():
            return permissions.install_rule(open_to_all)

        def done(future):
            ok, detail = future.result()
            self.permissionDone.emit(ok, detail)

        pool = ThreadPoolExecutor(max_workers=1)
        pool.submit(job).add_done_callback(done)
