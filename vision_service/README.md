# Vision Service

Real-time bicep-curl form checker exposed over WebSocket to a browser.

- **Port:** 8001
- **Python:** 3.11 (MediaPipe 0.10.14 requires it)
- **Model source of truth:** `D:\Capstone_Project\models\autoencoder.onnx`, `threshold.json`, `rule_thresholds.json` -- same files `live_trainer.py` uses.

## First-time setup

From `D:\Capstone_Project\vision_service\`:

```powershell
# Fresh venv on Python 3.11 (adjust py -3.11 to your launcher tag)
py -3.11 -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

If pip complains about `mediapipe` requiring an older `protobuf` than another package already installed elsewhere, this venv is fresh -- there's nothing else installed, so it should succeed. If it fails, re-check that TensorFlow is NOT in this venv (it must not be; see the project's Section 8 notes).

## Run

```powershell
.\venv\Scripts\activate
uvicorn main:app --port 8001 --reload
```

Expected startup line:

```
INFO ... Loaded. AE threshold=0.1205  rule thresholds={'elbow_flare': <N>, 'partial_rep': ..., 'asymmetric': ...}
```

The service reads two env vars if present:
- `NUTRITION_URL` (default `http://localhost:8000`)
- `INTEGRATION_API_KEY` (default `dev-local-key`, matching the nutrition backend's `.env`)

## Sanity check

```powershell
Invoke-RestMethod http://localhost:8001/health | ConvertTo-Json -Depth 4
```

Should print the loaded thresholds.
