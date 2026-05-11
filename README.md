# Defectra Project Structure

This project is now split into dedicated frontend and backend folders so the landing page and model integration can evolve separately.

## Folders

- `frontend/`: React + Vite web app
- `backend/`: Python backend, model files, uploads, and future API helpers

## Add your backend files here

- `backend/app.py`: your existing Python backend entry file
- `backend/best_model.pt`: your current trained model weights location
- `backend/models/best_model.pt`: optional structured model location also supported by the backend
- `backend/uploads/`: uploaded files and generated outputs
- `backend/api/`: extra helper modules you split out later

## Frontend

```bash
cd frontend
npm run dev
```

The landing page stays at `/`, and the primary CTA buttons now open your live Gradio app at `http://127.0.0.1:7860` by default.
