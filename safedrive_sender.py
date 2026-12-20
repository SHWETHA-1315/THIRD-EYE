"""SafeDrive Android relay over a Windows outgoing Bluetooth SPP COM port.

Install: python -m pip install -r requirements.txt
Run:     python safedrive_sender.py --port COM7
Only SOS packets request a real SMS. PING and STATUS never request SMS.
"""
from __future__ import annotations
import argparse
import json
import logging
import queue
import re
import threading
import time
import uuid
from typing import Callable

LOG = logging.getLogger("safedrive")
COOLDOWN_SECONDS = 60

class RelayError(RuntimeError):
    pass

class UnknownOutcome(RelayError):
    """Phone may have accepted the alert. Check status; never retry with a new id."""

class BluetoothRelay:
    def __init__(self, port: str, *, transport=None, timeout: float = 12):
        self.port = port
        self.timeout = timeout
        self._serial = transport
        self._lock = threading.Lock()

    def _open(self):
        if self._serial is None or not self._serial.is_open:
            import serial
            self._serial = serial.Serial(self.port, baudrate=115200, timeout=.5, write_timeout=5)

    def close(self):
        if self._serial is not None:
            self._serial.close()

    def _request(self, packet: dict, timeout=None) -> dict:
        with self._lock:
            self._open()
            line = json.dumps(packet, ensure_ascii=True, separators=(",", ":")).encode() + b"\n"
            # After a partial write or lost acknowledgement, outcome is uncertain.
            try:
                written = self._serial.write(line)
                if written != len(line):
                    raise UnknownOutcome("Partial Bluetooth write; check this alert id before resending")
                self._serial.flush()
                deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
                buffer = bytearray()
                while time.monotonic() < deadline:
                    byte = self._serial.read(1)
                    if not byte:
                        continue
                    if byte == b"\n":
                        try:
                            reply = json.loads(buffer)
                        except (ValueError, UnicodeDecodeError):
                            buffer.clear()
                            continue
                        buffer.clear()
                        if isinstance(reply, dict) and reply.get("id") == packet["id"]:
                            return reply
                    else:
                        buffer.extend(byte)
                        if len(buffer) > 4096:
                            raise UnknownOutcome("Oversized reply; check the phone's message log")
                raise UnknownOutcome("No phone acknowledgement. Check STATUS for id " + packet["id"])
            except UnknownOutcome:
                self.close()
                raise
            except Exception as exc:
                self.close()
                raise UnknownOutcome("Bluetooth interrupted; phone may have received id " + packet["id"]) from exc

    def ping(self) -> dict:
        return self._request({"v": 1, "type": "PING", "id": uuid.uuid4().hex}, timeout=5)

    def motion(self) -> dict:
        return self._request({"v": 1, "type": "MOTION", "id": uuid.uuid4().hex}, timeout=1.5)

    def status(self, alert_id: str) -> dict:
        self._validate_id(alert_id)
        return self._request({"v": 1, "type": "STATUS", "id": alert_id})

    @staticmethod
    def _validate_id(alert_id: str):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{8,80}", alert_id):
            raise ValueError("Invalid alert id")

    def send_sos(self, message: str, *, alert_id: str | None = None, call: bool = False) -> dict:
        alert_id = alert_id or uuid.uuid4().hex
        self._validate_id(alert_id)
        message = "".join(" " if ord(c) < 32 else c for c in str(message)).strip()[:120]
        LOG.info("Sending SOS id=%s", alert_id)
        return self._request({"v": 1, "type": "SOS", "id": alert_id, "message": message, "call": bool(call)}, timeout=25)

class AlertBridge:
    """Nonblocking hook for an existing detection loop; does not perform detection.

    `trigger` returns the alert id, or None when a cooldown/pending alert blocks it.
    Failed/uncertain alerts are logged, not silently retried. Queued alerts expire
    after 15 seconds. on_result runs on this bridge's worker thread.
    """
    def __init__(self, port: str, on_result: Callable[[dict], None] | None = None):
        self.relay = BluetoothRelay(port)
        self.on_result = on_result or (lambda r: LOG.info("Phone: %s", r))
        self._queue = queue.Queue(maxsize=1)
        self._closed = threading.Event()
        self._lock = threading.Lock()
        self._last = float("-inf")
        self._thread = threading.Thread(target=self._run, name="SafeDriveBluetooth", daemon=True)
        self._thread.start()

    def trigger(self, message: str) -> str | None:
        with self._lock:
            now = time.monotonic()
            if self._closed.is_set() or now - self._last < COOLDOWN_SECONDS:
                return None
            alert_id = uuid.uuid4().hex
            try:
                self._queue.put_nowait((now, alert_id, message))
            except queue.Full:
                return None
            self._last = now
            return alert_id

    def _run(self):
        while not self._closed.is_set():
            try:
                queued, alert_id, message = self._queue.get(timeout=.5)
            except queue.Empty:
                continue
            try:
                if time.monotonic() - queued > 15:
                    result = {"id": alert_id, "status": "EXPIRED_BEFORE_SEND", "accepted": False}
                else:
                    result = self.relay.send_sos(message, alert_id=alert_id)
                self.on_result(result)
            except Exception as exc:
                self.on_result({"id": alert_id, "status": "CHECK_PHONE_UNKNOWN_OUTCOME", "error": str(exc)})
            finally:
                self._queue.task_done()
        self.relay.close()

    def close(self):
        self._closed.set()
        self._thread.join(timeout=15)


def list_ports():
    from serial.tools import list_ports as ports
    return list(ports.comports())


def main():
    parser = argparse.ArgumentParser(description="Laptop Bluetooth → Android → SOS SMS")
    parser.add_argument("--port", help="Windows outgoing Bluetooth COM port, for example COM7")
    parser.add_argument("--list", action="store_true", help="List serial ports; no SMS")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if args.list:
        for p in list_ports():
            print(f"{p.device}: {p.description}")
        return
    if not args.port:
        print("Ports:")
        for p in list_ports():
            print(f"  {p.device}: {p.description}")
        args.port = input("Outgoing Bluetooth COM port (example COM7): ").strip()
    relay = BluetoothRelay(args.port)
    last_id = None
    print("Phone: allow SMS/Nearby devices, save laptop + contacts, and Start relay.")
    print("PING = connection check (no SMS); SOS = real SMS; STATUS = last alert; QUIT = exit")
    try:
        while True:
            command = input("relay> ").strip().upper()
            try:
                if command in ("QUIT", "EXIT", "Q"):
                    break
                if command == "PING":
                    print(json.dumps(relay.ping(), indent=2))
                elif command == "SOS":
                    if input("This sends real SMS to saved contacts. Type SEND: ").strip() != "SEND":
                        continue
                    reason = input("Reason (example Driver unresponsive): ").strip() or "Driver safety alert"
                    last_id = uuid.uuid4().hex
                    print("Alert id:", last_id)
                    print(json.dumps(relay.send_sos(reason, alert_id=last_id), indent=2))
                    print("Queued means waiting for the phone/carrier result. Use STATUS.")
                elif command == "STATUS":
                    if not last_id:
                        last_id = input("Alert id: ").strip()
                    print(json.dumps(relay.status(last_id), indent=2))
                elif command:
                    print("Use PING, SOS, STATUS or QUIT")
            except Exception as exc:
                print("ERROR:", exc)
                if last_id:
                    print("Check phone log or STATUS for", last_id, "before retrying.")
    except (KeyboardInterrupt, EOFError):
        print("\nClosing Bluetooth connection")
    finally:
        relay.close()

if __name__ == "__main__":
    main()
