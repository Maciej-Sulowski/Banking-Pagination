# 0004. Repository security and branch protection

- Status: Accepted
- Date: 2026-12-14

## Context

The repository is public and has a single maintainer. Anyone can fork it and
open a pull request, but only the owner can push. The realistic risks are:

- takeover of the maintainer's GitHub account,
- credentials committed by accident,
- unreviewed or broken code reaching `main`,
- outside contributors abusing CI.

Most of the controls below live in GitHub settings rather than in the code, so
this record is the only place where they are written down.

## Decision

**Account.** Two-factor authentication is enabled, and a hardware security key
is used as the authentication method.

**Secrets.** GitHub secret scanning and push protection are enabled, so a push
containing a recognised credential is rejected. Locally, the pre-commit hook
`detect-private-key` is a second layer.

**`main` branch.** An active repository ruleset applies to the default branch:

- changes land through a pull request; the number of required approvals is 0,
  because a single maintainer cannot approve their own pull request,
- force pushes are blocked.

**CI hardening.** The workflow in `.github/workflows/backend.yml`:

- pins third-party actions to commit SHAs instead of mutable tags,
- grants the workflow token read-only access (`permissions: contents: read`),
- does not persist checkout credentials (`persist-credentials: false`),
- limits the job runtime with `timeout-minutes`.

## Alternatives considered

- **Requiring an approving review**: not workable for a single maintainer.
  The pull request requirement still leaves a reviewable history.
- **Classic branch protection rules**: rulesets are GitHub's current mechanism
  and offer the same controls with a clearer configuration.
- **Direct pushes to `main`**: rejected, because changes would skip the pull
  request history entirely.

## Consequences

- Every change, including documentation, goes through a pull request.
- The pull request requirement is process discipline, not a second pair of
  eyes. It protects against accidental pushes, not against a compromised
  maintainer account; that is what the hardware key is for.
- Passing CI is not enforced as a merge condition. The workflow runs on pull
  requests and reports its result, but the maintainer is responsible for
  checking it before merging.
- Dependency alerts and code scanning are not enabled yet. Adding them will be
  recorded in a separate ADR.
