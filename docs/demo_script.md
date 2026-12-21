# MYLOB (SE-200) Live Demo Script

Personalized feed: FastAPI + PostgreSQL 16 backend, Reddit-style React + TypeScript + Vite frontend.

## Live URLs (Zero Setup)

- **App (Vercel):** https://frontend-lime-three-40.vercel.app
- **API & Swagger Docs (Railway):** https://mylob-api-production.up.railway.app/docs
- **Demo account:** Click **Fill demo account** → **Log in** (`demo@mylob.app` / `DemoPassword123!`), or register a fresh account.

### Local Fallback

1. Start the database: `docker compose up -d db`
2. Start the API on port `8000`: `uvicorn --factory mylob.api.app:app_factory --reload`
3. Load showcase posts: `Get-Content db/seed_showcase.sql -Raw | docker compose exec -T db psql -U mylob -d mylob -v ON_ERROR_STOP=1`
   (Use `db/seed_demo.sql` instead when demonstrating 5,000 users / 50,000 posts.)
4. Start the frontend on port `3000`: `cd frontend && npm install && npm run dev`

Check both layouts: desktop (`1280x800`) and mobile (`390x844`, browser device toolbar).

## Walkthrough

1. **Architecture (1 min).** Modular monolith, clean layering: stdlib-only domain, application services + event bus, SQLAlchemy Core PostgreSQL adapters, FastAPI layer.
2. **Sign in & cold start vs personalized.** Register a fresh account to show cold-start, or click **Fill demo account** → **Log in** for the pre-seeded campus feed.
3. **Hubs & search.** Switch between the eight `h/*` hubs in the left sidebar and filter posts/topics/authors from the top search bar.
4. **Topics & interests.** Scroll **Your topics** in the right sidebar, toggle interests, click **Save topics**, and show the feed re-rank.
5. **Interactions & inline comments.** Upvote, save, follow an author, and open a post's inline comment drawer (`Comments`) to submit a reply (counter increments only on submit).
6. **Create a post.** Click **+ Create**, pick a hub, enter title/body, tag topics, publish, and show the new post pinned at the top of the feed (noting FR-13 excludes own posts from `GET /api/v1/feed`).
7. **Top-right Dev toggle.** Flip **Dev** ON to reveal API health, feed mode (`personalized` / `cold_start`), snapshot cursor status, scoring formula, diversity caps, `202 Accepted` telemetry notes, topic affinities, raw JSON metadata, and the **Algorithm weights** card; flip it OFF to return to the clean community view.

## Verified Results to Mention

- **111 automated tests passing, 0 skipped** with PostgreSQL (`79` unit/perf, `14` API support/architecture, `10` Postgres integration, `8` end-to-end API).
- `lint-imports`: **2 kept, 0 broken** (domain package is strictly stdlib-only).
- Load test (50 users, 5 min, 80/20 mix): **14,426 requests, 0.00% errors**, `GET /feed` p95 = **150 ms** (target `< 300 ms`).
- Frontend `npm run build` passes cleanly and live deployment is verified on Vercel + Railway with `0` console errors and `0` 4xx/5xx responses.
