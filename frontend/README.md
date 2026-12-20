# Hoopshelf frontend

SvelteKit single-page app, built to static files that the backend serves.

```sh
npm install
npm run dev          # dev server, expects the backend on its own port
npm run test:unit    # unit and component tests
npm run check        # type check
npm run lint         # prettier and eslint
npm run build        # static build into build/
npm run test:e2e     # end-to-end tests against the built app (run build first)
```

The end-to-end tests start the backend through `scripts/e2e-server.sh`. Install the browsers once with `npx playwright install`.
