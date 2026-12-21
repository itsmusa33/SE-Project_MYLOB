# MYLOB (SE-200) Live Demo Script

Personalized feed: FastAPI + PostgreSQL 16 backend, React + TypeScript + Vite demo client.

## Before the demo

1. Start the database: `docker compose up -d db`
2. Start the API: `uvicorn --factory mylob.api.app:app_factory --reload`
   (API docs at http://localhost:8000/docs)
3. Start the frontend: `cd frontend && npm install && npm run dev`
4. Open http://localhost:3000 in the browser.
5. Optional: seed demo data with `make seed` (5,000 users, 50,000 posts).

Check both layouts: desktop (1280x800) and mobile (390x844, browser device toolbar).

## Walkthrough

1. **Architecture (1 min).** Layered/clean design: framework-free domain,
   application services, PostgreSQL adapters, FastAPI layer.
2. **Feed hub.** Open the app and show the hub categories and the personalized feed.
3. **Cold start vs empty personalized hub.** Show the different empty-state messages.
4. **Topics and interests.** Follow topics and show how the feed changes.
5. **Interactions.** Like and bookmark items from the feed rows.
6. **Create a post.** Open the compose modal, publish a post, and show validation errors.
7. **Keyboard use.** Escape closes the modal, and focus rings are visible when tabbing.
8. **Pagination.** Load more items and show the retry control after a failed load.
9. **Admin debug view.** Show the score breakdown (interest, recency, engagement, follow, total).

## Results to mention

- 71 unit/performance tests and 12 API/architecture tests passing; 10 PostgreSQL integration tests and 7 end-to-end API tests passing.
- Load test (50 users, 5 min, 80/20 mix): 14,426 requests, 0.00% errors,
  GET /feed p95 = 150 ms (target < 300 ms).
- Production build passes (`npm run build`) at 1280x800 and 390x844.

## If something fails

- Frontend can't reach the API: check the backend is running on http://127.0.0.1:8000.
- Empty feed: run `make seed` or sign in as a seeded user.