from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import serial
from smartleia import LEIA, __version__


def test_version():
    assert __version__ == "1.1.0"


@pytest.mark.parametrize("outcomes", [
    ("ok",), ("busy",), ("bad_ack",), ("read_error",),
    ("bad_ack", "ok"), ("read_error", "busy"), ("busy", "bad_ack"),
])
def test_serial_discovery(monkeypatch, outcomes):
    devices = [SimpleNamespace(device="port" + str(i), vid=LEIA.USB_VID,
                               pid=LEIA.USB_PID) for i in range(len(outcomes))]
    monkeypatch.setattr(serial.tools.list_ports, "comports", lambda: devices)
    monkeypatch.setattr("smartleia.time.sleep", lambda _: None)
    handles = []

    def connect(device, **kwargs):
        result = outcomes[int(device[4:])]
        if result == "busy":
            raise serial.SerialException("busy")
        handle = Mock()
        handle.read_all.return_value = b""
        handle.read.return_value = b"W" if result == "ok" else b"?"
        if result == "read_error":
            handle.read.side_effect = serial.SerialException("disconnected")
        handles.append(handle)
        return handle

    reader = LEIA(serial_factory=connect, auto_open=False)
    if "ok" in outcomes:
        reader.open()
        assert reader.device == devices[outcomes.index("ok")].device
        assert reader.ser is handles[-1]
        assert reader.ser.timeout == 10
        reader.ser.close.assert_not_called()
        handles = handles[:-1]
    else:
        with pytest.raises(RuntimeError, match="No serial connection") as err:
            reader.open()
        assert isinstance(err.value.__cause__, (ConnectionError, serial.SerialException))
        assert not reader.device and not hasattr(reader, "ser")
    for handle in handles:
        handle.close.assert_called_once_with()


@pytest.mark.parametrize("failure", ["bad_ack", "disconnect"])
def test_explicit_port_can_retry_after_failure(monkeypatch, failure):
    monkeypatch.setattr("smartleia.time.sleep", lambda _: None)
    first, second = Mock(), Mock()
    first.read_all.return_value = second.read_all.return_value = b""
    first.read.return_value = b"?"
    second.read.return_value = b"W"
    if failure == "disconnect":
        first.read_all.side_effect = serial.SerialException("disconnected")
    factory = Mock(side_effect=[first, second])
    reader = LEIA(device="port0", serial_factory=factory, auto_open=False)
    with pytest.raises(ConnectionError if failure == "bad_ack" else serial.SerialException):
        reader.open()
    first.close.assert_called_once_with()
    assert not hasattr(reader, "ser")
    reader.open()
    assert reader.ser is second and second.timeout == 10
    second.close.assert_not_called()
