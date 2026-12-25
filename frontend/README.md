# HushCanary frontend

Clean light-mode UI for the public judge demo. Talks to the FastAPI JSON routes at `NEXT_PUBLIC_API_BASE_URL`.

```bash
cp .env.example .env.local   # NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8765
npm install
npm run dev                  # http://localhost:3000
```

Demo payouts stay on the labelled MOCK rail. The UI never invents benchmark numbers.
