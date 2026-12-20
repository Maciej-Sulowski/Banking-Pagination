# Frontend

React single-page application. See
[ADR 0002](../docs/adr/0002-modular-monolith-in-a-monorepo.md) for the folder
structure and [ADR 0003](../docs/adr/0003-technology-stack.md) for the stack.

## Requirements

- Node.js 26 (see `.nvmrc`)

## Commands

```bash
npm ci                 # install the locked dependencies
npm run dev            # run the dev server on http://localhost:5173
npm run lint           # lint
npm run format         # format
npm run typecheck      # type check
npm test               # run tests once
npm run test:watch     # run tests on every change
npm run build          # build for production into dist/
npm run api:generate   # regenerate the API types (requires uv)
```

## Structure

```
src/
  app/        entry point, providers, router and routes
  features/   one folder per business domain
  shared/     UI components, utilities and the API client
  test/       test setup and helpers
```

Routes are files in `src/app/routes`. The dev server and the build regenerate
`src/app/routeTree.gen.ts` from them; commit it together with the routes.

## API types

`openapi.json` is exported from the backend, and `src/shared/api/schema.gen.ts`
is generated from it. After changing the API, run `npm run api:generate` and
commit both files. CI fails when they are out of date.

The dev server proxies `/api` to the backend on `http://localhost:8000`, so the
browser sees a single origin.

## Session

[ADR 0006](../docs/adr/0006-authentication-strategy.md) describes the tokens.
`src/features/auth/session.ts` implements the client side:

- the access token is kept in memory only, and a page load restores it from the
  refresh cookie,
- a request rejected with 401 is repeated once with a new token,
- concurrent requests share one refresh call, and a lock shared by all tabs
  keeps two tabs from using the same refresh token,
- signing in or out in one tab reaches the others, and cached data is removed
  whenever the user changes.

Pages under `src/app/routes/_authenticated` require a signed-in user.

## UI components

Components in `src/shared/ui` come from [shadcn/ui](https://ui.shadcn.com/):
`npx shadcn@latest add <component>`.
