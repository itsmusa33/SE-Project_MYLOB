# MYLOB Feed Frontend

React 19 + TypeScript frontend built with Vite 6, styled as a clean Reddit-style campus feed with all algorithm and diagnostic details tucked behind a top-right **Dev** toggle.

## Live Deployment

- **App (Vercel):** https://frontend-lime-three-40.vercel.app
- **Demo account:** Click **Fill demo account** → **Log in** (`demo@mylob.app` / `DemoPassword123!`), or create a new account with **Sign up**.

In production, `frontend/vercel.json` rewrites `/api/:path*` and `/health` same-origin to the Railway FastAPI backend (`https://mylob-api-production.up.railway.app`).

## Prerequisites (Local Dev)

- Node.js 22 (or LTS) and npm
- The MYLOB backend API running on port `8000`

## Local Setup

```bash
cd frontend
npm install
npm run dev
```

Open port `3000` in your browser.

## API Proxy

The Vite dev server (port `3000`) proxies `/api` and `/health` to the backend on port `8000` with `changeOrigin` enabled (configured in `vite.config.ts`). Start the backend first, or API requests will fail.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Starts the Vite dev server on port `3000` |
| `npm run build` | Type-checks with `tsc -b`, then builds with Vite |
| `npm run preview` | Serves the production build locally |

## Walkthrough

1. Sign up for a new account or click **Fill demo account** → **Log in**.
2. Pick 3–10 topics in the scrollable **Your topics** card and click **Save topics**.
3. Browse **Home** or switch between the eight `h/*` hubs in the left sidebar.
4. Search posts, topics, or `u/authors` from the top search bar.
5. Upvote, save, follow authors, open inline comment threads, or publish a new post with **+ Create**.
6. Toggle **Dev** in the top-right corner to inspect API health, feed mode, diversity caps, `202 Accepted` telemetry notes, topic affinity decimals, raw JSON metadata, and the scoring weights formula.
