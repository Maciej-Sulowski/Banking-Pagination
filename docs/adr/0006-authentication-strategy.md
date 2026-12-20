# 0006. Authentication strategy

- Status: Accepted
- Date: 2026-12-15

## Context

The API serves a single-page application (SPA) used by bank customers and by
back-office staff. It must:

- identify the user on every request,
- distinguish customers from staff (role-based access control),
- let the user stay signed in across page reloads without re-entering the
  password,
- limit the damage of a stolen token,
- resist password guessing and account enumeration.

The main threat to tokens in a SPA is cross-site scripting (XSS): any script
running on the page can read `localStorage`, `sessionStorage` and JavaScript
variables, but not `HttpOnly` cookies.

## Decision

### Two tokens with different jobs

| | Access token | Refresh token |
| --- | --- | --- |
| Purpose | Authorise API requests | Obtain a new access token |
| Format | Signed JWT (HS256) | Random opaque string (256 bits) |
| Lifetime | 10 minutes | 12 hours, renewed on every use |
| Stored by the client | In memory only | `HttpOnly` cookie |
| Stored by the server | Not stored | SHA-256 hash in the database |
| Sent as | `Authorization: Bearer` header | Cookie, only to `/api/v1/auth` |

The **access token** is short-lived, so a leaked token is useful for minutes,
not days. Its claims (`sub`, `role`, `type`, `iss`, `aud`, `iat`, `exp`) are
validated on every request, and the accepted algorithm is fixed to prevent
algorithm-confusion attacks.

The **refresh token** is never readable by JavaScript. Its cookie is set with
`HttpOnly`, `Secure`, `SameSite=Strict` and `Path=/api/v1/auth`, so the browser
sends it only to the authentication endpoints and never on cross-site requests.
The database stores only its hash, so a database leak does not reveal usable
tokens.

After a page reload the SPA has no access token. It calls `/auth/refresh`, and
the cookie restores the session silently.

### Refresh token rotation and reuse detection

Every call to `/auth/refresh` revokes the presented token and issues a new one
in the same **family** (one family per login). If a token that was already
rotated is presented again, either the legitimate client or an attacker holds a
stolen copy. The server cannot tell which, so it revokes the **whole family**
and both must sign in again.

Each revoked token records why it was revoked: rotation, logout, reuse or a
deactivated account. Only a token that was rotated counts as reuse. A token
presented after logout is simply rejected, so it does not raise a false alarm.

Every change to a user's tokens happens while holding a lock on the user's row.
Locking only the presented token would let a concurrent refresh issue a token
that the revocation does not see.

### Current user and roles

Each authenticated request loads the user from the database. A deactivated
user or a changed role takes effect immediately instead of after the access
token expires. Roles are `customer` and `staff`. Ownership of resources (a
customer sees only their own accounts) is checked in the data access layer, not
only by role.

### Passwords and login

- Passwords are hashed with **Argon2id**, the winner of the Password Hashing
  Competition and the first choice in the OWASP Password Storage Cheat Sheet.
- Login returns the same error for an unknown email, a wrong password and a
  deactivated account. For an unknown email, a dummy hash is still verified, so
  the response time does not reveal whether the account exists.
- Password hashes are upgraded on the next successful login when the hashing
  parameters change.
- Login attempts are **rate limited**. Accounts are not locked, because
  locking lets an attacker block any user by guessing wrong on purpose. For the
  same reason, the tight limit on one account counts failed attempts per pair
  of email address and client IP address, so an attacker elsewhere cannot use
  it to block the owner:

  | Limit | Counts | Default | Stops |
  | --- | --- | --- | --- |
  | Per client IP address | Every attempt | 10 per minute | One client trying many accounts |
  | Per email and IP address | Failed attempts | 5 per minute and 10 per hour | One client guessing one password |
  | Per email address | Failed attempts | 100 per hour | A distributed attack on one account |

  IPv6 clients are counted by their /64 network, because one client usually
  controls all of it. Attempts still in progress take up the allowance too, so
  parallel requests cannot exceed a limit.

  An attempt over any limit is refused before the password is checked, so a
  blocked attacker does not learn whether the password was correct.

## Alternatives considered

- **Server-side sessions with a session cookie**: simpler and easy to revoke,
  and a strong default for a SPA on the same domain. Rejected for this project
  because token-based authentication, rotation and reuse detection are part of
  what it sets out to demonstrate. The design above keeps the main benefit of
  sessions: the long-lived credential stays in an `HttpOnly` cookie.
- **Tokens in `localStorage`**: survive reloads without a refresh call, but
  any XSS vulnerability exposes them.
- **Long-lived access tokens without refresh tokens**: a stolen token stays
  valid for its whole lifetime, and revoking it requires a server-side
  denylist, which removes the benefit of stateless tokens.
- **OAuth2 password flow with form-encoded login**: offers Swagger UI's login
  dialog, but forces form encoding on an otherwise JSON API. Swagger UI accepts
  a pasted bearer token instead.
- **External identity provider** (Keycloak, Auth0, Entra ID): the right choice
  for a production bank, adding multi-factor authentication and single sign-on.
  Out of scope, because the project demonstrates the underlying mechanics. The
  token-based API would let such a provider replace the login endpoint later.

## Consequences

- An access token cannot be revoked before it expires; the 10-minute lifetime
  bounds that window. Deactivation still takes effect immediately, because the
  user is loaded on every request.
- Each authenticated request costs one primary-key lookup.
- Two browser tabs refreshing with the same token at the same moment trigger
  reuse detection and sign the user out. The SPA must share one refresh call
  between concurrent requests.
- `SameSite=Strict` is the defence against cross-site request forgery for the
  cookie-based endpoints. The API and the SPA must be served from the same site.
- The rate limiter keeps its counters in memory, so the limits apply per
  application process. Running several instances requires shared storage such
  as Redis.
- The per-email limit can still be used to block an account, but only by an
  attacker who controls at least 10 networks: the 100 failures per hour for the
  account divided by the 10 allowed from one network. Clients that share the
  owner's public IP address can block the owner on that address.
- Expired refresh tokens are deleted when their owner next signs in or refreshes
  a session. Tokens of users who never return stay until a scheduled cleanup job
  is added. Reuse of a deleted token is rejected, but no longer detected.
- Passwords are hashed in a small thread pool, so logins do not block other
  requests. When many arrive at once, logins wait for each other.
- Sessions renew while the user is active and end after 12 hours of
  inactivity; there is no absolute session lifetime yet.
