# HushCanary frontend

Light + Dark Mode UI for the public judge demo. Browser calls use same-origin `/api/*` and `/health`; `next.config.ts` rewrites them to `BACKEND_ORIGIN` (default `https://hushcanary.onrender.com`).

```bash
cp .env.example .env.local   # local: BACKEND_ORIGIN=http://127.0.0.1:8765
npm ci
npm run dev                  # http://localhost:3000
```

Pages: `/` landing, `/judge` live demo, `/runs` verified runs ledger, `/receipts` confidential receipts ledger, `/benchmarks` measured results, `/how-it-works`, and `/judge/runs/{id}` permalink.

Theme follows `localStorage.hc-theme`, then `prefers-color-scheme`. `NEXT_PUBLIC_API_BASE_URL` is only an optional fallback for local non-Next setups; leave it blank normally so the browser stays on one origin. Demo payouts stay on the labelled MOCK rail. The UI never invents benchmark numbers.
