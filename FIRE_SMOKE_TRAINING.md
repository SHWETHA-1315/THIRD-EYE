# THIRD EYE R19 — Train your own fire/smoke model

## 1. Run locally (Windows + NVIDIA GPU)

Stop THIRD EYE while training to leave GPU/RAM available. On the HP Victus RTX 5060, start with batch 8 at 640 pixels. Use a recent compatible NVIDIA driver and Existing Python 3.14 x64 is supported (3.11–3.13 also accepted). PyTorch 2.10.0 / torchvision 0.25.0 CUDA 12.8 wheels are available for Windows Python 3.14. The optional Windows `py` launcher is not required. If Python 3.14 is already installed, you do not need to install another Python. The existing dashboard environment is left untouched. For a nonstandard Python location, set `$env:THIRDEYE_TRAIN_PYTHON` to its full python.exe path before launching training.

```powershell
cd "$env:USERPROFILE\THIRDEYE"
git pull origin main
.\TRAIN_FIRE_SMOKE.cmd --epochs 50 --batch 8 --device 0
```

This installs a separate `.train-venv` on first run, downloads the Kaggle D-Fire YOLO dataset and base YOLOv8n weights, validates the dataset split and class mapping, trains, evaluates on the held-out test split and exports ONNX. First-time internet and substantial disk space are required; downloads and training can take a long time. If CUDA setup fails, stop and inspect the output (do not overwrite the dashboard's Python environment). If GPU memory runs out, rerun with `--batch 4`.

Data sources:
- [D-Fire original project](https://github.com/gaia-solutions-on-demand/DFireDataset) (original image/annotation sources and citation instructions)
- [Kaggle version linked by D-Fire](https://www.kaggle.com/datasets/sayedgamal99/smoke-fire-detection-yolo)

If the automatic download requires Kaggle authentication or fails, download and extract the ready-to-use dataset manually, then run:

```powershell
.\TRAIN_FIRE_SMOKE.cmd --dataset "D:\DFire" --epochs 50 --batch 8 --device 0
```

If a dataset has no class YAML, confirm the class ID order from its publisher/labels and supply e.g. `--source-classes smoke fire`. Both classes must appear in train, validation and test. Use `--prepare-only` to check the dataset without training. The prep step prints class counts and true background/empty annotation counts. It excludes an entire image when an annotation is malformed (including zero width/height), records rejected images in `training_data/invalid_labels.json`, and writes per-split valid image lists. The original downloaded dataset is not modified.

## 2. Make white-smoke and cabin/screen examples more reliable

D-Fire covers broad visual conditions but is not proof of performance in a vehicle interior. Create an additional labelled dataset of images from **your actual webcam view or safely recorded clips of fire/smoke displayed on a screen**. Never create fire or expose anyone to smoke to obtain training images.

Suggested starting collection, not a required or validated dataset size:
- 300–500 white/gray visible smoke images: small and large plumes, left/right/top/bottom/center, different backgrounds, bright and dim scenes.
- 300–500 fire/flame images: different locations, sizes and lighting.
- 300–500 negatives: white walls, shirts, fog/steam (label as background only if not your target), sunlight, orange objects, bright screens, ordinary camera frames.
- Label the entire visible region of every smoke plume and flame with tight YOLO bounding boxes. Do not label white objects as smoke or orange objects as fire. Keep consecutive frames from one recording together in a single split to avoid inflated validation scores. Hold out separate clips and camera locations for test.

Use an annotation tool such as CVAT or LabelImg to export YOLO detection labels. The expected layout is:

```
D:\FireSmokeCustom\
  data.yaml
  train\images\
  train\labels\
  valid\images\
  valid\labels\
  test\images\
  test\labels\
```

Class names and order in the YAML must match the downloaded dataset. Example (verify actual order first):

```yaml
names: [smoke, fire]
nc: 2
```

To fine-tune on both datasets:

```powershell
.\TRAIN_FIRE_SMOKE.cmd --extra-dataset "D:\FireSmokeCustom" --epochs 50 --batch 8 --device 0
```

Important: dataset labels must refer to the same classes, with no overlapping train/validation/test footage. Keep private driver footage local. Check third-party data/model licenses before sharing weights or images.

## 3. Use the trained model in THIRD EYE

Successful training writes:

- `training_runs\fire_smoke_<timestamp>\weights\best.pt` — the trained checkpoint.
- `training_runs\fire_smoke_<timestamp>\heldout_test_metrics.json` — actual held-out test metrics.
- `models\fire-smoke-custom.onnx` — verified-shape local inference model.
- `models\fire-smoke-custom.json` — class mapping, SHA256 and test metrics.

The dashboard uses the custom model automatically when the ONNX and its matching manifest are present. The original external weights remain untouched. Run:

```powershell
.\SETUP_FIRE_SMOKE.cmd
.\OPEN_NEW_DASHBOARD.cmd
```

The assistant cannot train on your laptop's GPU from this workspace; you must run the command and inspect the real metrics. Look for **Fire/smoke AI ready · locally trained YOLOv8n** in model status. Show independent held-out clips in the camera view, and test smoke and flames at all screen positions (including near the borders), small sizes, with/without a face. The trained ONNX uses centered full-frame letterboxing, not a driver-face ROI.

Precision, recall and mAP must be measured from independent data; performance from warehouse/outdoor datasets does not guarantee in-cabin behavior. Inspect confusion matrix, smoke recall, fire recall, false warnings per minute, and actual latency. Tune dataset/thresholds on validation clips, not the held-out test set. Detection is experimental; false positives and missed hazards are possible. Not a certified fire alarm.
