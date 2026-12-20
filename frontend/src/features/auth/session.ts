import { ApiError } from "@/shared/api/errors";

import { type Credentials, login, logout, refresh } from "./api";

const NAME = "auth-session";

/**
 * - `unknown`: the refresh cookie has not been tried yet, for example after a page load
 * - `signed-in`: an access token is in memory
 * - `signed-out`: the API has confirmed that there is no session
 */
type State =
  { status: "unknown" } | { status: "signed-in"; accessToken: string } | { status: "signed-out" };

/** Why the user of this tab may have changed. */
export type SessionChange = "expired" | "signed-out" | "changed-in-another-tab";

/**
 * Run calls that change the refresh cookie one at a time, across all tabs.
 *
 * Two tabs refreshing at once would send the same token twice. The API treats that as theft
 * and ends the session (see ADR 0006).
 */
function exclusive<Result>(task: () => Promise<Result>): Promise<Result> {
  // Web Locks exist only in secure contexts, and not in the test environment.
  return "locks" in navigator ? navigator.locks.request(NAME, task) : task();
}

export type Session = ReturnType<typeof createSession>;

/**
 * Keep the user signed in.
 *
 * The access token lives only in this closure: never in localStorage, where any injected
 * script could read it, and never in React state, where developer tools would show it.
 */
export function createSession() {
  let state: State = { status: "unknown" };
  let pendingRefresh: Promise<string | undefined> | undefined;
  const listeners = new Set<(change: SessionChange) => void>();
  const otherTabs = new BroadcastChannel(NAME);

  function notify(change: SessionChange) {
    for (const listener of listeners) {
      listener(change);
    }
  }

  // Another tab signed in or out, so the shared cookie may now belong to someone else.
  otherTabs.onmessage = () => {
    state = { status: "unknown" };
    notify("changed-in-another-tab");
  };

  async function requestNewToken() {
    const wasSignedIn = state.status === "signed-in";
    try {
      const { access_token: accessToken } = await refresh();
      state = { status: "signed-in", accessToken };
      return accessToken;
    } catch (error) {
      // Only a 401 ends the session. A network or server error says nothing about it.
      if (!(error instanceof ApiError && error.status === 401)) {
        throw error;
      }
      state = { status: "signed-out" };
      if (wasSignedIn) {
        notify("expired");
      }
      return undefined;
    }
  }

  /** Exchange the cookie for a new access token. Concurrent callers share one request. */
  function refreshToken() {
    pendingRefresh ??= exclusive(requestNewToken).finally(() => {
      pendingRefresh = undefined;
    });
    return pendingRefresh;
  }

  return {
    /** Return the access token, restoring the session if needed, or undefined if signed out. */
    async getAccessToken() {
      switch (state.status) {
        case "signed-in":
          return state.accessToken;
        case "signed-out":
          return undefined;
        case "unknown":
          return refreshToken();
      }
    },

    /** Return a token newer than the one the API has just rejected. */
    async replaceToken(rejectedToken: string) {
      // Another request may have refreshed the token in the meantime.
      if (state.status === "signed-in" && state.accessToken === rejectedToken) {
        return refreshToken();
      }
      return this.getAccessToken();
    },

    async login(credentials: Credentials) {
      await exclusive(async () => {
        const { access_token: accessToken } = await login(credentials);
        state = { status: "signed-in", accessToken };
        otherTabs.postMessage(null);
      });
    },

    /** Rejects if the API cannot be reached: only the API can remove the HttpOnly cookie. */
    async logout() {
      await exclusive(async () => {
        await logout();
        state = { status: "signed-out" };
        otherTabs.postMessage(null);
      });
      notify("signed-out");
    },

    /** Call the listener when the user of this tab may have changed. */
    subscribe(listener: (change: SessionChange) => void) {
      listeners.add(listener);
    },

    close() {
      listeners.clear();
      otherTabs.close();
    },
  };
}
