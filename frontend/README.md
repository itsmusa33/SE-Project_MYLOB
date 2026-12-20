# MYLOB Feed Frontend

React 19 + TypeScript frontend built with Vite 6.

## Prerequisites

- Node.js (LTS) and npm
- The MYLOB backend API running on http://127.0.0.1:8000

## Local setup

1. Go to the frontend folder:

       cd frontend

2. Install dependencies:

       npm install

3. Start the dev server:

       npm run dev

4. Open http://localhost:3000 in your browser.

## API proxy

The Vite dev server (port 3000) proxies these paths to the backend at
`http://127.0.0.1:8000`, with `changeOrigin` enabled:

| Path      | Target                  |
|-----------|-------------------------|
| `/api`    | http://127.0.0.1:8000   |
| `/health` | http://127.0.0.1:8000   |

This lets the frontend call the backend without CORS problems during
development. The proxy is configured in `vite.config.ts`. Start the backend
first, or API requests will fail.

## Scripts

| Command           | What it does                                      |
|-------------------|---------------------------------------------------|
| `npm run dev`     | Starts the Vite dev server on port 3000           |
| `npm run build`   | Type-checks with `tsc -b`, then builds with Vite  |
| `npm run preview` | Serves the production build locally               |

## Production build

    npm run build

The output is written to `frontend/dist`. To check it locally, run
`npm run preview`.

## Demo walkthrough

1. Start the backend, then run `npm run dev` and open http://localhost:3000.
2. The feed hub loads items from the `/api` backend.
3. A user with no history sees the cold-start message; a user with an empty
   personalized hub sees different wording.
4. Follow topics to personalize the feed.
5. Like and bookmark items directly from the feed rows.