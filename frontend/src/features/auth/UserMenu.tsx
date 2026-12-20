import { useMutation } from "@tanstack/react-query";

import { Button } from "@/shared/ui/button";

import type { CurrentUser } from "./api";

interface UserMenuProps {
  user: CurrentUser;
  onSignOut: () => Promise<void>;
}

export function UserMenu({ user, onSignOut }: UserMenuProps) {
  const signOut = useMutation({ mutationFn: onSignOut });

  return (
    <div className="flex items-center gap-4">
      {signOut.isError && (
        <p role="alert" className="text-sm text-destructive">
          Signing out failed. You are still signed in.
        </p>
      )}
      <span className="text-sm text-muted-foreground">{user.full_name}</span>
      <Button
        variant="outline"
        size="sm"
        disabled={signOut.isPending}
        onClick={() => {
          signOut.mutate();
        }}
      >
        Sign out
      </Button>
    </div>
  );
}
