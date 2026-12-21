import { useState } from "react";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/shared/ui/alert-dialog";
import { Button } from "@/shared/ui/button";

import type { Customer } from "./api";
import { useDeactivateCustomer } from "./use-deactivate-customer";

export function DeactivateCustomerButton({ customer }: { customer: Customer }) {
  const [isOpen, setIsOpen] = useState(false);
  const deactivate = useDeactivateCustomer();

  return (
    <AlertDialog
      open={isOpen}
      onOpenChange={(open) => {
        setIsOpen(open);
        deactivate.reset();
      }}
    >
      <AlertDialogTrigger asChild>
        <Button variant="outline" size="sm" aria-label={`Deactivate ${customer.full_name}`}>
          Deactivate
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Deactivate {customer.full_name}?</AlertDialogTitle>
          <AlertDialogDescription>
            {customer.email} will be signed out and will not be able to sign in again. Accounts and
            transactions are kept.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {deactivate.isError && (
          <p role="alert" className="text-sm text-destructive">
            Deactivating the customer failed. Please try again.
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={deactivate.isPending}>Cancel</AlertDialogCancel>
          {/* Not AlertDialogAction, which closes the dialog before the result is known. */}
          <Button
            variant="destructive"
            disabled={deactivate.isPending}
            onClick={() => {
              deactivate.mutate(customer.id, {
                onSuccess: () => {
                  setIsOpen(false);
                },
              });
            }}
          >
            {deactivate.isPending ? "Deactivating…" : "Deactivate"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
