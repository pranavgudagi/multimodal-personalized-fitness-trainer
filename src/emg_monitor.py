"""Read Arduino EMG without blocking the camera loop."""

import math
import re
from collections import deque
from threading import Event, Lock, Thread
from time import monotonic
from typing import NamedTuple, Optional


class Sample(NamedTuple):
    timestamp: float
    activation: int
    envelope: Optional[float]


def parse_sample(line, timestamp):
    status = re.search(r"bicep\s*:\s*(activated|active|relaxed)\b", line, re.I)
    signal = re.search(r"signal\s*:\s*(-?\d+(?:\.\d+)?)", line, re.I)
    try:
        if status:
            activation = int(status[1].lower() != "relaxed")
            envelope = float(signal[1]) if signal else None
        else:
            millis, raw, value, state = line.split(",")
            int(millis)
            int(raw)
            activation, envelope = int(state), float(value)
    except ValueError:
        return None
    if activation not in (0, 1) or (envelope is not None and not math.isfinite(envelope)):
        return None
    return Sample(timestamp, activation, envelope)


class EMGMonitor:
    def __init__(self, port, baud):
        self.samples = deque(maxlen=5000)
        self.lock = Lock()
        self.stop = Event()
        self.message = "Looking for Arduino"
        self.thread = Thread(target=self.read, args=(port, baud), daemon=True)
        self.thread.start()

    def read(self, port, baud):
        try:
            import serial
            from serial.tools.list_ports import comports
        except ImportError:
            self.message = "Install pyserial to enable EMG"
            return

        while not self.stop.is_set():
            try:
                ports = list(comports()) if not port else []
                arduino = [p for p in ports if "arduino" in p.description.lower()]
                candidates = arduino or ports
                device = port or (candidates[0].device if len(candidates) == 1 else None)
                if device is None:
                    self.message = "Plug in Arduino or select it with --emg-port"
                else:
                    with serial.Serial(device, baud, timeout=0.2) as connection:
                        self.message = f"Waiting for data on {device} at {baud} baud"
                        while not self.stop.is_set():
                            line = connection.readline()
                            stamp = monotonic()
                            if not line.endswith(b"\n"):
                                continue
                            line = line.decode(errors="ignore").strip()
                            sample = parse_sample(line, stamp)
                            if sample is not None:
                                with self.lock:
                                    self.samples.append(sample)
                                self.message = "Check Arduino output if the stream paused"
                            elif "calibrat" in line.lower() or "flex" in line.lower():
                                self.message = line
            except (OSError, serial.SerialException) as exc:
                self.message = "Check Arduino connection; close Serial Monitor"
                print(f"EMG: {exc}")
            with self.lock:
                self.samples.clear()
            self.stop.wait(2)

    def aligned(self, frame_time, seconds=5.0):
        with self.lock:
            return [sample for sample in self.samples
                    if frame_time - seconds <= sample.timestamp <= frame_time]

    def close(self):
        self.stop.set()
        self.thread.join(timeout=1)
