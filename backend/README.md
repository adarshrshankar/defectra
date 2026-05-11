# Backend

Use this folder for the Python API and model-serving code.

## Recommended placement

- `app.py`: main backend entry point
- `best_model.pt`: current model weights location
- `models/best_model.pt`: optional structured model location also supported
- `uploads/`: temporary uploads and generated outputs
- `api/`: optional helper modules and split-out backend logic

## Next step

Copy your current `app.py` to `backend/app.py`, copy `best_model.pt` to `backend/models/best_model.pt`, and then expose an endpoint the frontend can call from the demo page.
