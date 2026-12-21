/**
 * Choose the page numbers to show: the first, the last and those around the current one.
 * Each `null` stands for a gap.
 */
export function getPageItems(current: number, last: number) {
  const pages = [1, current - 1, current, current + 1, last].filter(
    (page, index, all) => page >= 1 && page <= last && all.indexOf(page) === index,
  );
  return pages.flatMap((page, index) => {
    const previous = pages[index - 1] ?? page - 1;
    if (page - previous === 2) {
      // A gap of one page takes as much space as its number.
      return [page - 1, page];
    }
    return page - previous > 2 ? [null, page] : [page];
  });
}
