# Multimodal Personalized Fitness Trainer with RealTime Posture Correction and Nutrition Feedback

AI Personal Fitness Tracker (PW26_GT05) brings the live curl trainer, Arduino EMG display, and nutrition dashboard into one repository. The browser sends camera frames to a Python vision service. Completing a session sends its workout summary to the nutrition API. The browser also reads EMG from a local Arduino over Web Serial.

## Start on Windows

Install **Python 3.11**, **Node.js 22 with npm**, and Git. Use Chrome or Edge on localhost for camera and serial access. Run the following PowerShell commands from the repository root, using a separate terminal for each service.

**1. Nutrition API**

```powershell
cd nutrition-platform/backend
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Verify at http://localhost:8000/api/health or browse http://localhost:8000/docs. SQLite is created locally. The default rule-based nutrition flow works without an external provider key.

**2. Vision service**

```powershell
cd vision_service
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn main:app --port 8001
```

Check http://localhost:8001/health. The trained ONNX model and thresholds are included under `models/`.

**3. Frontend**

```powershell
cd nutrition-platform/frontend
npm ci
npm run dev -- --port 5173
```

Open http://localhost:5173, set up a profile, then choose **Start exercising**. Allow camera access and start the session once the vision service is ready. For EMG, connect the Arduino, close other serial monitors, select its firmware baud rate, then choose **Connect EMG**. The display accepts four-field serial lines (`milliseconds,raw_adc,envelope,activation`) or status lines such as `BICEP: RELAXED`. EMG is optional. Use **Complete workout** to submit the session. Manual and sample workouts are available in the workout log.

For subsequent launches, run only the final command from each terminal. If you change the integration key, configure the same `INTEGRATION_API_KEY` in the nutrition and vision processes. The local development defaults match. Keep private configuration in local environment files or process variables.

## Other entry points

- **Desktop trainer:** from the root, run `.\vision_service\.venv\Scripts\python -m pip install pyserial` and then `.\vision_service\.venv\Scripts\python src/live_trainer.py`. To choose a device, append `--emg-port COM3 --emg-baud 115200` using your actual port and baud rate.
- **Standalone sensor dashboard:** install `streamlit streamlit-autorefresh pyserial numpy pandas plotly` in a separate Python environment, then run `python -m streamlit run nutrition-platform/emg_dashboard.py --server.port 8501`. Only one application can use the Arduino serial port at a time.
- **Backend tests:** from `nutrition-platform/backend`, run `.\.venv\Scripts\python -m pytest tests -q`.
- **Frontend production build:** from `nutrition-platform/frontend`, run `npm run build`.

## Project resources

- [Vision service protocol](vision_service/README.md) and [training pipeline notes](PROJECT_DETAILS.txt)
- [Nutrition architecture](nutrition-platform/docs/ARCHITECTURE.md), [API reference](nutrition-platform/docs/API.md), and [integration guide](nutrition-platform/docs/INTEGRATION_GUIDE.md)
- [Pose processing and training scripts](src/) and [trained models and calibration parameters](models/)
- [EMG wiring diagrams](docs/hardware/)

The bundled model supports inference immediately. For retraining, supply videos locally and generate pose sequences and training windows under `data/`. Videos and derived datasets stay local.
