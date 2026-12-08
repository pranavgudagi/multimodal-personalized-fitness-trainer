# Codex Project Handoff

## Project

- Name: Multimodal Personalized Fitness Trainer with RealTime Posture Correction and Nutrition Feedback.
- Short name: AI Personal Fitness Tracker. This repository contains the bicep-curl vision and EMG components.
- Repository root: `D:\Capstone_Project`
- Git repository: `pranavgudagi/Multi-Model-Fitness-trainer`
- Primary language: Python 3.
- Main pieces:
  - Offline pose extraction, windowing, training, calibration, and evaluation in `src\`.
  - Real-time desktop trainer in `src\live_trainer.py`.
  - Browser-facing FastAPI/WebSocket service in `vision_service\main.py`.

## Read These First

1. `PROJECT_DETAILS.txt` - project overview, original pipeline, metrics, and usage notes.
2. `vision_service\README.md` - setup and run instructions for the WebSocket service.
3. `src\pose_utils.py` - the shared 33-to-17 landmark conversion and normalization logic.
4. `src\live_trainer.py` - desktop inference and rep counting behavior.
5. `vision_service\main.py` - browser/WebSocket integration behavior.

## Source-of-Truth Files

Runtime inputs:

- `models\autoencoder.onnx` - inference model used by both runtimes.
- `models\threshold.json` - chosen anomaly threshold (`chosen_threshold`).
- `models\rule_thresholds.json` - elbow-flare, partial-rep, and asymmetry thresholds.

Do not replace these with values hardcoded elsewhere. If retraining or recalibrating:

- Update `src\live_trainer.py`, `vision_service\main.py`, calibration, and evaluation consistently.
- Preserve the 60-frame, 17-joint, 3-coordinate input shape.
- Preserve the existing hip-centered, torso-scaled normalization.

## Architecture and Data Flow

1. MediaPipe processes video/webcam frames.
2. `src\pose_utils.py` converts 33 MediaPipe landmarks to 17 H36M-style joints.
3. Poses are hip-centered and divided by torso length.
4. The current window size is 60 frames.
5. Elbow angles determine the contraction/extension rep state:
   - Contracted: average elbow angle below 90 degrees.
   - Extended: average elbow angle above 130 degrees.
6. The ONNX autoencoder calculates reconstruction error.
7. Three calibrated geometric rules run on the completed window:
   - Elbow flare: `hip_shoulder_elbow_angle`
   - Partial rep: `elbow_angle_range`
   - Asymmetry: `max_lr_elbow_angle_diff`
8. A rep is `GOOD` only when no rule fires and autoencoder error is below the selected threshold.

## Critical Implementation Invariants

- Mirror (`cv2.flip(frame, 1)`) frames in `vision_service\main.py` before MediaPipe. It must match `src\live_trainer.py` and training extraction.
- Keep MediaPipe remapping and normalization centralized in `src\pose_utils.py`.
- The classifier input is `(1, 60, 51)` float32.
- The raw pose sequence shape is `(N, 17, 3)`.
- The live rule uses `peak shoulder angle`, averaged across left/right arms.
- The live elbow-range and asymmetry calculations must remain in sync with `src\calibrate_rules.py`.
- `vision_service\main.py` counts only `GOOD` reps in `rep_count`; every completed rep is stored in `attempts`.
- Form mistakes sent to the nutrition integration use canonical labels:
  - `elbow_flare`
  - `partial_rep`
  - `asymmetric`
  - `form_anomaly`

## Desktop Commands

Run from `D:\Capstone_Project`:

```powershell
.\.venv\Scripts\activate
python src\live_trainer.py
```

Training pipeline, in order:

```powershell
python src\extract_poses.py
python src\make_windows.py
python src\prepare_dataset.py
python src\train_autoencoder.py
python src\calibrate_threshold.py
python src\export_to_onnx.py
python src\extract_labeled.py
python src\calibrate_rules.py
python src\evaluate.py
```

Optional utility:

```powershell
python src\recalibrate_live.py
```

## Vision Service Commands

Use Python 3.11. MediaPipe 0.10.14 is not compatible with the project as a general 3.13 environment.

```powershell
Set-Location D:\Capstone_Project\vision_service
.\venv\Scripts\activate
uvicorn main:app --port 8001 --reload
```

Expected health check:

```powershell
Invoke-RestMethod http://localhost:8001/health | ConvertTo-Json -Depth 4
```

WebSocket:

- Endpoint: `ws://localhost:8001/ws`
- Send `{"type":"start","user_id":"...","weight_kg":70}` before frames.
- Send raw JPEG bytes for frames.
- Send `{"type":"complete"}` to submit the workout and end the session.

Environment variables:

- `NUTRITION_URL`, default `http://localhost:8000`
- `INTEGRATION_API_KEY`, default `dev-local-key`
- The default integration key should match the separate nutrition backend `.env`.

## Key Directories

- `src\` - training and desktop/inference scripts.
- `vision_service\` - FastAPI/WebSocket service and its Python 3.11 environment.
- `data\raw_sequences\` - extracted `(N,17,3)` sequences and metadata.
- `data\labeled_sequences\` - labeled category sequences used for rule calibration/evaluation.
- `data\windows\` - 60-frame training windows and manifests.
- `models\` - ONNX/Keras models, thresholds, metrics, histories, plots.
- `videos\` - original source videos; currently absent from the working tree even though tracked files are in Git history.

## Important Generated Outputs

- `data\labeled_sequences\manifest.json`
- `data\windows\manifest.json`
- `data\windows\manifest_full.json`
- `data\windows\X_train.npy`
- `data\windows\X_val.npy`
- `data\windows\split_info.json`
- `models\autoencoder.keras`
- `models\autoencoder.onnx`
- `models\threshold.json`
- `models\rule_thresholds.json`
- `models\evaluation_results.json`
- `models\confusion_matrix.png`

## Current Repository State

- `src\live_trainer.py` is locally modified and should be retained.
- `vision_service\` is untracked and contains the active WebSocket service.
- `data\labeled_sequences\` is untracked but contains active calibration/evaluation data.
- Several rule/model evaluation outputs under `models\` are untracked.
- All 16 `videos\correct\*.mp4` files are deleted from the current working tree; do not mistake this for a request to restore or delete them.
- `PROJECT_DETAILS.txt` is untracked and contains useful handoff context.
- `.venv\` and `vision_service\venv\` are local virtual environments and should not be committed.

Before destructive or broad cleanup, inspect `git status --short` and preserve unrelated user changes.

## Known Implementation Risks

- There are no established unit-test or test-directory conventions in this repository.
- `src\evaluate.py` uses a mean shoulder angle for its shoulder metric, while `src\calibrate_rules.py`, `src\live_trainer.py`, and `vision_service\main.py` use peak shoulder angle. Reconcile this before relying on evaluation numbers for changed logic.
- Recalibration scripts overwrite threshold/model artifacts. Review diffs and keep backups of the relevant JSON/ONNX outputs.
- The old original-project metrics and newer labeled-rule metrics are not necessarily directly comparable.
- Do not modify threshold JSON files manually unless the task explicitly asks for calibration.
- Do not assume the nutrition backend is running. The vision service should return a clear WebSocket error if `/api/integration/workout-result` is unavailable.

## Validation Before Completion

Use the smallest relevant validation:

1. Syntax: `python -m compileall src vision_service\main.py`
2. Vision service: start uvicorn, then call `/health`.
3. Desktop: run `python src\live_trainer.py` and verify a webcam window opens.
4. ML changes: run the relevant calibration/evaluation script and compare generated JSON/plot outputs.
5. Integration changes: test the `/ws` protocol with the nutrition backend only if it is running.

There is no current test suite. Add focused tests only for behavior actually introduced or changed.

## Change Checklist

- Inspect existing code and repository status before editing.
- Preserve the 60-frame and 17-joint preprocessing contract.
- Keep desktop and WebSocket inference logic in sync.
- Add no TensorFlow dependency to `vision_service\venv`; it is intended for ONNX inference only.
- Use Python 3.11 for MediaPipe-compatible vision work.
- Do not commit virtual environments, caches, secrets, or large raw video/model artifacts unless the user explicitly requests it.
- Report test results and file changes clearly, including artifacts that could not be rebuilt.
