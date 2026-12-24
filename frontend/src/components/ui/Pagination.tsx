import { Button } from './Button';

interface PaginationProps {
  page: number;
  pageSize: number;
  totalItems: number;
  onPageChange: (page: number) => void;
  label?: string;
}

export function Pagination({
  label = 'Table pages',
  onPageChange,
  page,
  pageSize,
  totalItems,
}: PaginationProps) {
  if (
    !Number.isInteger(page) ||
    !Number.isInteger(pageSize) ||
    !Number.isFinite(totalItems) ||
    pageSize < 1 ||
    totalItems < 0
  ) {
    return null;
  }

  const pageCount = Math.ceil(totalItems / pageSize);
  const currentPage =
    pageCount === 0 ? 0 : Math.min(Math.max(page, 1), pageCount);
  const start = totalItems === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const end = Math.min(currentPage * pageSize, totalItems);

  return (
    <nav aria-label={label} className="pagination">
      <p aria-live="polite">
        {start}–{end} of {totalItems}
      </p>
      <div className="pagination__controls">
        <Button
          disabled={currentPage <= 1 || pageCount === 0}
          onClick={() => onPageChange(currentPage - 1)}
          size="small"
          variant="outline"
        >
          Previous
        </Button>
        <span aria-current="page" className="pagination__current">
          Page {currentPage} of {pageCount}
        </span>
        <Button
          disabled={currentPage >= pageCount || pageCount === 0}
          onClick={() => onPageChange(currentPage + 1)}
          size="small"
          variant="outline"
        >
          Next
        </Button>
      </div>
    </nav>
  );
}
