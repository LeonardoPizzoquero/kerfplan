# kerfplan web

The kerfplan cutting-plan calculator as a static site: fill in the bars you have and the pieces
you need, get the plan drawn to scale under a tape measure, download it as CSV or print it for
the saw. Everything runs in the browser; nothing is sent to a server.

## How the solver stays honest

`src/solver/` is a line-by-line TypeScript port of `src/kerfplan/algorithms.py` and
`planner.py`, including a port of CPython's Mersenne Twister so the local search makes the same
random choices. `scripts/parity_fixtures.py` runs the Python library on 45 orders, 40 knapsack
fills, 5 shop scenarios and the random generator, and writes the results to
`src/solver/__fixtures__/parity.json`. `src/solver/parity.test.ts` requires the TypeScript code to
return exactly the same plans. CI regenerates the fixtures from Python and fails if they changed
without being committed.

The local search runs until it stops improving (or for 1 second, as in Python), in a Web Worker
so the page stays responsive.

## Develop

```bash
npm ci
npm run dev          # http://localhost:5173
npm test             # unit, parity and page tests (Vitest, Testing Library)
npm run lint         # oxlint
npm run typecheck    # TypeScript 7
npm run format       # Prettier
npm run build        # static files in dist/
```

After any change to the Python solvers, from the repository root:

```bash
python web/scripts/parity_fixtures.py
```

On Windows, TypeScript 7 cannot read its own files from very long paths. If `npm run typecheck`
panics with "lib.d.ts does not exist", work from a shorter folder.

## Deploy

Any static host works. On Vercel, import the repository and set the **root directory** to `web`;
the Vite preset needs no other settings.

The design is described in [DESIGN.md](DESIGN.md).
