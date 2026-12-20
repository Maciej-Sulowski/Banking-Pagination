/** Shown when a page takes longer than a moment to load. */
export function PendingPage() {
  return (
    <p role="status" className="p-8 text-center text-muted-foreground">
      Loading…
    </p>
  );
}
