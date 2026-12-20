import { createFileRoute, Link, Outlet, redirect } from "@tanstack/react-router";

import { currentUserQuery } from "@/features/auth/api";
import { UserMenu } from "@/features/auth/UserMenu";

/**
 * Parent of every page that needs a signed-in user.
 *
 * This only decides what to show. The API enforces access to the data.
 */
export const Route = createFileRoute("/_authenticated")({
  beforeLoad: async ({ context: { queryClient, session }, location }) => {
    if ((await session.getAccessToken()) !== undefined) {
      try {
        return { user: await queryClient.query(currentUserQuery) };
      } catch (error) {
        // The session may have ended during the request, for example for a deactivated user.
        if ((await session.getAccessToken()) !== undefined) {
          throw error;
        }
      }
    }
    // eslint-disable-next-line @typescript-eslint/only-throw-error -- the router's own API
    throw redirect({
      to: "/login",
      search: location.href === "/" ? {} : { redirect: location.href },
    });
  },
  component: AuthenticatedLayout,
});

function AuthenticatedLayout() {
  const { user, session } = Route.useRouteContext();

  return (
    <>
      <header className="border-b">
        <div className="mx-auto flex max-w-5xl items-center justify-between p-4">
          <Link to="/" className="font-semibold">
            Banking
          </Link>
          <UserMenu user={user} onSignOut={() => session.logout()} />
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-4 py-8">
        <Outlet />
      </main>
    </>
  );
}
