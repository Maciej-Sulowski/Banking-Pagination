# 0001. Record architecture decisions

- Status: Accepted
- Date: 2026-12-10

## Context

Architecture decisions are often made in conversations and lost over time.
Later contributors (including the original author) see the result in the code
but not the reasoning, the constraints at the time, or the options that were
rejected. This makes it hard to tell whether a decision still holds when the
context changes.

## Decision

Record every architecturally significant decision as a short Markdown file in
`docs/adr/`, following the MADR structure: context, decision, alternatives
considered and consequences.

A decision is significant when it is costly to reverse or affects more than
one module, for example the choice of a framework, a pagination strategy or an
authentication scheme.

## Alternatives considered

- **Wiki or external documents**: drift away from the code and are not
  reviewed together with the change they describe.
- **No written records**: the reasoning lives only in people's heads.

## Consequences

- Decisions are versioned and reviewed together with the code.
- Writing an ADR takes a few minutes per decision.
- Accepted ADRs are not edited; a changed decision gets a new ADR that
  supersedes the old one, which keeps the history intact.
