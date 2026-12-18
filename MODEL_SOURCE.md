# SafeDrive checkpoint

- Publisher: raj5517, Hugging Face community model (model card states MIT).
- Model card: https://huggingface.co/raj5517/safedrive-model
- File: https://huggingface.co/raj5517/safedrive-model/blob/main/yolo_safedrive.pt
- Download: https://huggingface.co/raj5517/safedrive-model/resolve/main/yolo_safedrive.pt
- SHA256: 9a46d477e85b2a42ba976976d0b2bca4f0ec3fe787ea24095d957bc0d14e3215
- Save as models/driver_behaviour.pt. The installer verifies the published hash before loading the third-party PyTorch checkpoint; a matching hash verifies integrity, not safety or performance. Only use trusted checkpoints. Ultralytics has separate licensing terms.
- The publisher describes YOLOv8n, cigarette, seatbelt_on, seatbelt_off among 9 classes. Model binary download was blocked in this environment; actual checkpoint load and live accuracy remain unverified here. Use the one-time installer on your Windows laptop.
- The system is a prototype, not a certified safety device. Do not rely on it while driving.
