import { Link } from "@tanstack/react-router";

import { Button } from "@/shared/ui/button";

import { getPageItems } from "./page-items";

interface PaginationProps {
  page: number;
  pageCount: number;
}

/** Links instead of buttons, so that a page can be opened in a new tab or bookmarked. */
export function Pagination({ page, pageCount }: PaginationProps) {
  const pageLink = (target: number, label: string, ariaLabel?: string) =>
    target < 1 || target > pageCount ? (
      <Button variant="outline" size="sm" disabled>
        {label}
      </Button>
    ) : (
      <Button asChild variant={target === page ? "default" : "outline"} size="sm">
        <Link
          from="/customers"
          to="."
          search={(previous) => ({ ...previous, page: target })}
          aria-label={ariaLabel}
          aria-current={target === page ? "page" : undefined}
        >
          {label}
        </Link>
      </Button>
    );

  return (
    <nav aria-label="Pages">
      <ul className="flex flex-wrap items-center gap-1">
        <li>{pageLink(page - 1, "Previous")}</li>
        {getPageItems(page, pageCount).map((item, index) => (
          <li key={item ?? `gap-${String(index)}`}>
            {item === null ? (
              <span className="px-2 text-muted-foreground">…</span>
            ) : (
              pageLink(item, String(item), `Page ${String(item)}`)
            )}
          </li>
        ))}
        <li>{pageLink(page + 1, "Next")}</li>
      </ul>
    </nav>
  );
}
