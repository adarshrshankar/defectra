export const DEMO_ROUTE = '/demo';
export const DEMO_URL = import.meta.env.VITE_GRADIO_URL?.trim() || 'http://127.0.0.1:7860';

export function openDemoWorkspace() {
  window.location.assign(DEMO_URL);
}
