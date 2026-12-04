import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server stays on 5173 because the FastAPI app allows that origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
  },
});
