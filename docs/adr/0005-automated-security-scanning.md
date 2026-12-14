# 0005. Automated security scanning

- Status: Accepted
- Date: 2026-12-14

## Context

[ADR 0004](0004-repository-security-and-branch-protection.md) covers access to
the repository and basic secret protection, and leaves code scanning and
dependency updates open. Three risks remain:

- secrets that GitHub push protection does not recognise, such as generic
  passwords or signing keys,
- vulnerable patterns in our own code,
- outdated or vulnerable dependencies, including GitHub Actions that are
  pinned to a commit SHA and therefore never update on their own.

## Decision

**Secrets: gitleaks** scans the full git history on every pull request, on
every push to `main` and weekly. The binary is pinned by version and checksum.

**Code: CodeQL** analyses Python and the GitHub Actions workflows on the same
triggers, using the `security-extended` query suite. TypeScript is added
together with the frontend.

**Dependencies: Dependabot** opens weekly pull requests for Python packages,
GitHub Actions and pre-commit hooks. Minor and patch updates are grouped.
Version updates wait seven days after a release, which gives the community
time to spot a compromised package. Security updates are not delayed.

The workflow has no path filter, because a secret can be committed in any file.

## Alternatives considered

- **gitleaks-action**: a wrapper around the same binary. Calling the binary
  directly avoids one more third-party action with access to the workflow
  token.
- **CodeQL default setup**: needs no workflow file, but its configuration lives
  in GitHub settings, where it is neither versioned nor reviewed.
- **Renovate**: more configurable, but requires installing a third-party app.
  Dependabot is built into GitHub and sufficient for this repository.

## Consequences

- Scan configuration is versioned and reviewed like any other code.
- Dependabot does not update the gitleaks binary; its version and checksum are
  bumped manually.
- Scans can report false positives, which have to be triaged.
- Dependabot alerts and security updates must be enabled in the repository
  settings; the configuration file only controls version updates.
- As in ADR 0004, a failing scan is visible on the pull request but does not
  block merging.
