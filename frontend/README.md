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
```
