# Frontend Setup Instructions

## Prerequisites
- Node.js 20+ (verified with Node v25.6.1)
- npm 10+

## Local Setup

1. Navigate to `frontend/`:
   ```powershell
   cd frontend
   ```
2. Install dependencies (includes `react-markdown` and `remark-gfm` for skill preview rendering):
   ```powershell
   npm install
   ```
3. Create environment file:
   ```powershell
   Copy-Item .env.example .env
   ```
   Ensure `VITE_API_BASE_URL` matches your running FastAPI server (`http://127.0.0.1:8000/api/v1`).
4. Start the Vite dev server:
   ```powershell
   npm run dev
   ```

## Available Scripts

- `npm run dev` — Start development server on `http://127.0.0.1:5173`
- `npm run lint` — Run TypeScript type-checking (`tsc --noEmit`)
- `npm run build` — Type-check and create production bundle in `frontend/dist`
- `npm run preview` — Preview production build locally
