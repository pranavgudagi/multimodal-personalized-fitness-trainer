import threading
import time
from collections import deque
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import serial
import serial.tools.list_ports
import streamlit as st
from streamlit_autorefresh import st_autorefresh


st.set_page_config(
    page_title="EMG Muscle Activity Monitor",
    page_icon="💪",
    layout="wide",
)

WINDOW = 500
REFRESH_MS = 250


class EMGReader:
    def __init__(self):
        self.lock = threading.Lock()
        self.ser = None
        self.thread = None
        self.running = False
        self.samples = deque(maxlen=5000)
        self.messages = deque(maxlen=30)
        self.error = None
        self.connected = False
        self.calibration_message = "Not connected"
        self.last_data_time = None

    def connect(self, port, baud):
        self.disconnect()
        try:
            self.ser = serial.Serial(port, baud, timeout=0.2)
            # Opening an Uno serial connection commonly resets the board.
            time.sleep(2)
            self.ser.reset_input_buffer()
            self.running = True
            self.connected = True
            self.error = None
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            return True
        except Exception as exc:
            self.error = str(exc)
            self.connected = False
            return False

    def disconnect(self):
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self.connected = False

    def _read_loop(self):
        while self.running and self.ser:
            try:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if not line:
                    continue

                # Display Arduino calibration/status messages in the dashboard.
                lower = line.lower()
                if not line.startswith(tuple("0123456789")) or "," not in line:
                    with self.lock:
                        self.messages.append((datetime.now(), line))
                        if "keep your biceps relaxed" in lower:
                            self.calibration_message = "Calibration: keep muscle relaxed"
                        elif "flex your biceps" in lower:
                            self.calibration_message = "Calibration: flex and hold"
                        elif "starting emg stream" in lower:
                            self.calibration_message = "Calibration complete — live stream"
                    continue

                parts = line.split(",")
                if len(parts) != 4:
                    continue

                try:
                    timestamp_ms = int(parts[0])
                    raw_adc = int(parts[1])
                    envelope = float(parts[2])
                    activation = int(parts[3])
                except ValueError:
                    continue

                # Accept only the expected binary activation field.
                if activation not in (0, 1):
                    continue

                row = {
                    "time": time.time(),
                    "arduino_ms": timestamp_ms,
                    "raw_adc": raw_adc,
                    "envelope": envelope,
                    "activation": activation,
                }
                with self.lock:
                    self.samples.append(row)
                    self.last_data_time = time.time()

            except Exception as exc:
                with self.lock:
                    self.error = str(exc)
                self.running = False
                self.connected = False
                break

    def snapshot(self):
        with self.lock:
            return list(self.samples), list(self.messages), self.calibration_message, self.error


if "emg_reader" not in st.session_state:
    st.session_state.emg_reader = EMGReader()
if "demo_started" not in st.session_state:
    st.session_state.demo_started = False
if "demo_phase" not in st.session_state:
    st.session_state.demo_phase = "Waiting to start"
if "seen_activation" not in st.session_state:
    st.session_state.seen_activation = False
if "rep_count" not in st.session_state:
    st.session_state.rep_count = 0
if "last_state" not in st.session_state:
    st.session_state.last_state = 0
if "csv_rows" not in st.session_state:
    st.session_state.csv_rows = []


reader = st.session_state.emg_reader

st.title("💪 EMG Muscle Activity Monitor")
st.caption("Live biceps activity • Arduino Uno • Muscle Sensor V3.0")

with st.sidebar:
    st.header("Device connection")
    ports = [p.device for p in serial.tools.list_ports.comports()]
    selected_port = st.selectbox(
        "Arduino serial port",
        options=ports if ports else ["COM3"],
        help="Select the COM port shown for your Arduino in Windows Device Manager.",
    )
    baud = st.selectbox("Baud rate", [115200, 9600], index=0)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Connect", use_container_width=True):
            if reader.connect(selected_port, baud):
                st.success("Connected")
            else:
                st.error(reader.error or "Connection failed")
    with c2:
        if st.button("Disconnect", use_container_width=True):
            reader.disconnect()
            st.info("Disconnected")

    st.divider()
    st.write("**Connection status**")
    st.success("Connected") if reader.connected else st.warning("Not connected")
    st.caption("Close Arduino Serial Monitor before connecting here.")

    if st.button("Reset demo", use_container_width=True):
        st.session_state.demo_started = False
        st.session_state.demo_phase = "Waiting to start"
        st.session_state.seen_activation = False
        st.session_state.rep_count = 0
        st.session_state.last_state = 0

samples, messages, calibration_message, error = reader.snapshot()

if reader.connected:
    st_autorefresh(interval=REFRESH_MS, key="emg_refresh")

if error:
    st.error(f"Serial error: {error}")

st.info(calibration_message)

# Guided demo state machine: relax -> flex -> relax -> completed.
if st.session_state.demo_started and samples:
    current_state = samples[-1]["activation"]
    previous_state = st.session_state.last_state

    if st.session_state.demo_phase == "Relax your muscle":
        if current_state == 0:
            st.session_state.demo_phase = "Flex your muscle"
    elif st.session_state.demo_phase == "Flex your muscle":
        if current_state == 1 and previous_state == 0:
            st.session_state.seen_activation = True
            st.session_state.demo_phase = "Now relax your muscle"
    elif st.session_state.demo_phase == "Now relax your muscle":
        if current_state == 0 and st.session_state.seen_activation:
            st.session_state.rep_count += 1
            st.session_state.demo_phase = "Demo completed"

    st.session_state.last_state = current_state

if not st.session_state.demo_started:
    st.session_state.last_state = samples[-1]["activation"] if samples else 0

top1, top2, top3, top4 = st.columns(4)
current_activation = samples[-1]["activation"] if samples else 0
current_envelope = samples[-1]["envelope"] if samples else 0.0
current_raw = samples[-1]["raw_adc"] if samples else 0

with top1:
    st.metric("Muscle status", "ACTIVE" if current_activation else "RELAXED")
with top2:
    st.metric("Current envelope", f"{current_envelope:.2f} ADC")
with top3:
    st.metric("Raw sensor reading", f"{current_raw}")
with top4:
    st.metric("Completed flex–relax cycles", st.session_state.rep_count)

st.divider()

left, right = st.columns([2, 1])
with left:
    st.subheader("Guided muscle activity demo")
    phase = st.session_state.demo_phase
    if phase == "Waiting to start":
        st.warning("Ready? Start the demo when the participant is relaxed.")
    elif phase == "Relax your muscle":
        st.info("🟦 STEP 1 — Keep your biceps relaxed.")
    elif phase == "Flex your muscle":
        st.success("💪 STEP 2 — FLEX your biceps and hold briefly.")
    elif phase == "Now relax your muscle":
        st.info("🟦 STEP 3 — RELAX your biceps.")
    else:
        st.success("✅ Demo completed: flexion and relaxation detected.")

    if not st.session_state.demo_started:
        if st.button("▶ Start guided demo", type="primary", disabled=not reader.connected):
            st.session_state.demo_started = True
            st.session_state.demo_phase = "Relax your muscle"
            st.session_state.seen_activation = False
            st.session_state.rep_count = 0
            st.session_state.last_state = current_activation
            st.rerun()

with right:
    st.subheader("How to demonstrate")
    st.markdown(
        "1. Connect the Arduino.\\n"
        "2. Complete the sensor calibration prompts shown above.\\n"
        "3. Click **Start guided demo**.\\n"
        "4. Follow the on-screen relax → flex → relax instructions.\\n"
        "5. Show the live waveform and detected state to the panel."
    )

st.divider()
st.subheader("Live signal")

if samples:
    df = pd.DataFrame(samples[-WINDOW:])
    df["elapsed"] = df["time"] - df["time"].iloc[0]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["elapsed"],
        y=df["envelope"],
        mode="lines",
        name="EMG activity envelope",
        line=dict(width=2),
    ))
    fig.update_layout(
        height=350,
        margin=dict(l=20, r=20, t=25, b=20),
        xaxis_title="Time (seconds)",
        yaxis_title="Envelope (ADC deviation)",
        template="plotly_white",
        legend=dict(orientation="h"),
    )
    st.plotly_chart(fig, use_container_width=True)

    raw_fig = go.Figure()
    raw_fig.add_trace(go.Scatter(
        x=df["elapsed"],
        y=df["raw_adc"],
        mode="lines",
        name="Raw ADC",
    ))
    raw_fig.update_layout(
        height=220,
        margin=dict(l=20, r=20, t=25, b=20),
        xaxis_title="Time (seconds)",
        yaxis_title="ADC (0–1023)",
        template="plotly_white",
    )
    st.plotly_chart(raw_fig, use_container_width=True)

    # Calculate rolling descriptive features from the envelope.
    env = df["envelope"].to_numpy(dtype=float)
    rms = float(np.sqrt(np.mean(env ** 2)))
    mav = float(np.mean(np.abs(env)))
    f1, f2 = st.columns(2)
    f1.metric("Window RMS (envelope)", f"{rms:.2f}")
    f2.metric("Window MAV (envelope)", f"{mav:.2f}")

    export_df = pd.DataFrame(samples)
    csv_data = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇ Download recorded EMG CSV",
        data=csv_data,
        file_name=f"emg_demo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
    )
else:
    st.warning("No valid EMG samples received yet. Connect the Arduino and wait for calibration to finish.")

with st.expander("Recent Arduino messages"):
    if messages:
        for timestamp, message in list(messages)[-15:]:
            st.text(f"{timestamp.strftime('%H:%M:%S')}  {message}")
    else:
        st.caption("No Arduino messages received yet.")

st.caption(
    "Research note: this sensor output is an activity envelope, not raw bipolar EMG. "
    "RMS/MAV shown here are calculated on the envelope and should be labelled accordingly."
)
