# Frontend setup (Windows PowerShell)

Requires **Node.js 22 LTS** (minimum 20.19). Check with `node --version`.

## First time
```powershell
cd frontend
npm ci                  # installs exactly what package-lock.json says
```

## Everyday
```powershell
# terminal 1: the API (see docs/backend-setup.md)
cd backend; ..\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload

# terminal 2: the website  ->  http://localhost:5173
cd frontend; npm run dev
```

| Command | What it does |
|---|---|
| `npm run dev` | dev server with hot reload |
| `npm run lint` | ESLint, zero warnings allowed |
| `npm test` | all tests (Vitest + Testing Library) |
| `npm run build` | production bundle in `frontend/dist` |

Run `npm run lint && npm test && npm run build` before every push; CI runs the same three.

## How the browser talks to the API
The app only ever calls `/api/...` on its own origin. Vite (dev) and Nginx (production, Week 8)
forward that to FastAPI and strip the `/api` prefix. Same origin means **no CORS settings** are
needed on the backend, which is one less thing to misconfigure.

## Sessions and tokens
- Access and refresh tokens are held **in memory only**. They are never put in `localStorage`
  or `sessionStorage` (a test enforces this), so an injected script cannot read them from storage.
- Consequence for now: reloading the page signs you out. Week 7 moves the refresh token into an
  `httpOnly` cookie, which fixes that without exposing it to JavaScript.
- A 401 triggers one refresh and a retry. Parallel requests share one refresh, because the
  server treats a reused refresh token as theft and revokes the whole login.

## Design tokens
`tailwind.config.js` is extracted from the Stitch design export. Use token classes instead of
raw values: `bg-dark-surface`, `text-dark-on-surface-variant`, `text-headline-lg`,
`p-gutter-lg`, `rounded`. Prices, quantities and timestamps get the `num` class (monospace,
tabular figures). Fonts are installed from npm and bundled locally, so no external font host is
needed and the Content-Security-Policy can stay strict.

## Adding a page
1. Create `src/pages/XxxPage.jsx` (use `Card`, `Input`, `Button`, `Alert` from `components/ui`).
2. Add a `<Route>` in `src/App.jsx`; put it inside `<ProtectedRoute>` if it needs a login.
3. Add a link to `NAV_ITEMS` in `components/layout/AppLayout.jsx`.
4. Write a test next to it that drives the page through the UI with `mockBackend` from
   `src/test/fakeApi.js`.
