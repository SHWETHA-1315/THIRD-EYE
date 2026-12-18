"""Copy this pattern into the existing laptop detection project.

This file defines an integration hook; it does NOT simulate a detection or send
SMS when merely imported. Change COM7 to the phone's outgoing Bluetooth port.
"""
from safedrive_sender import AlertBridge

bridge = None

def start_sos_relay(port="COM7"):
    global bridge
    bridge = AlertBridge(port, on_result=lambda result: print("SOS relay:", result))


def on_confirmed_emergency(reason):
    # Call ONLY when the existing detection project's SOS condition is confirmed.
    # Do not invoke for every normal blink or yawn.
    if bridge is None:
        raise RuntimeError("Call start_sos_relay first")
    return bridge.trigger(reason)


def stop_sos_relay():
    global bridge
    if bridge is not None:
        bridge.close()
        bridge = None
