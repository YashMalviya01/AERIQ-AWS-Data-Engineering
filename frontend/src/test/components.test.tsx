import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Plane } from 'lucide-react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { KPICard } from '../components/analytics/KPICard';
import { getChartAnimation } from '../components/motion/AnimationPrimitives';
import { Button } from '../components/ui/Button';
import { DataTable } from '../components/ui/DataTable';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { SearchInput } from '../components/ui/SearchInput';
import { Select } from '../components/ui/Select';
import { Tabs } from '../components/ui/Tabs';
import { Tooltip } from '../components/ui/Tooltip';
import { formatNumber } from '../lib/format';

describe('analytical components', () => {
  it('formats numbers and renders KPI values on a white page-accented surface', async () => {
    const { container } = render(
      <div data-page-accent="flight-radar">
        <KPICard
          formatter={(value) => formatNumber(value, { maximumFractionDigits: 0 })}
          icon={Plane}
          sparkline={[4, 7, 5]}
          title="Sample count"
          unit="records"
          value={1284}
        />
      </div>,
    );

    const card = screen.getByRole('article');
    const icon = container.querySelector('.kpi-card__icon');
    const sparkline = screen.getByRole('img', {
      name: 'Sample count historical values',
    });

    expect(formatNumber(12345.678, { maximumFractionDigits: 1 })).toBe(
      '12,345.7',
    );
    expect(card.classList.contains('card')).toBe(true);
    expect(icon?.getAttribute('style')).toContain(
      'color: var(--page-accent)',
    );
    expect(sparkline.querySelector('path[stroke="var(--page-accent)"]')?.getAttribute('stroke')).toBe(
      'var(--page-accent)',
    );
    expect(screen.getByLabelText('Sample count: 1,284')).toBeTruthy();
    await waitFor(() => {
      expect(screen.getByText('1,284')).toBeTruthy();
    });
    expect(screen.getByText('records')).toBeTruthy();
  });

  it('does not turn unavailable KPI values or comparisons into zero', () => {
    render(
      <KPICard
        title="Unavailable metric"
        trend={{ label: 'historical comparison', value: Number.NaN }}
        value={null}
      />,
    );

    expect(screen.getByLabelText('Unavailable metric: unavailable')).toBeTruthy();
    expect(screen.getByText('—')).toBeTruthy();
    expect(screen.queryByText('0')).toBeNull();
    expect(screen.queryByText('historical comparison')).toBeNull();
  });

  it('disables chart entrance animation when reduced motion is requested', () => {
    expect(getChartAnimation('line', true).animationDuration).toBe(0);
    expect(getChartAnimation('line', false).animationDuration).toBeGreaterThan(0);
  });
});

describe('reusable UI components', () => {
  it('renders button variants and prevents activation when disabled', () => {
    const onClick = vi.fn();
    const variants = ['primary', 'secondary', 'outline', 'ghost', 'danger'] as const;

    render(
      <div>
        {variants.map((variant) => (
          <Button key={variant} variant={variant}>
            {variant}
          </Button>
        ))}
        <Button disabled onClick={onClick}>
          Disabled action
        </Button>
      </div>,
    );

    for (const variant of variants) {
      expect(
        screen.getByRole('button', { name: variant }).className,
      ).toContain(`button--${variant}`);
    }

    const disabledButton = screen.getByRole('button', {
      name: 'Disabled action',
    });
    expect(disabledButton.hasAttribute('disabled')).toBe(true);
    fireEvent.click(disabledButton);
    expect(onClick).not.toHaveBeenCalled();
  });

  it('announces loading, empty, and error states and invokes retry actions', () => {
    const onRetry = vi.fn();

    render(
      <>
        <LoadingState label="Loading sample" lines={2} />
        <EmptyState description="There are no rows." title="No rows" />
        <ErrorState
          description="The sample could not be loaded."
          onRetry={onRetry}
          title="Load failed"
        />
      </>,
    );

    expect(screen.getByRole('status', { name: 'Loading sample' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'No rows' })).toBeTruthy();
    expect(screen.getByRole('alert')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it('labels input controls and exposes tooltip text to keyboard users', () => {
    render(
      <>
        <SearchInput label="Search samples" placeholder="Search..." />
        <Select
          label="Sample range"
          options={[
            { label: 'One day', value: 'day' },
            { label: 'One week', value: 'week' },
          ]}
        />
        <Tooltip content="Additional sample details">
          <span>Sample details</span>
        </Tooltip>
      </>,
    );

    expect(screen.getByRole('searchbox', { name: 'Search samples' })).toBeTruthy();
    expect(screen.getByRole('combobox', { name: 'Sample range' })).toBeTruthy();
    expect(screen.getByRole('tooltip').textContent).toBe(
      'Additional sample details',
    );
    expect(screen.getByText('Sample details').parentElement?.tabIndex).toBe(0);
  });

  it('supports arrow-key navigation between tabs', () => {
    function TabsExample() {
      const [value, setValue] = useState('first');

      return (
        <Tabs
          items={[
            { content: 'First panel', label: 'First', value: 'first' },
            { content: 'Second panel', label: 'Second', value: 'second' },
            {
              content: 'Disabled panel',
              disabled: true,
              label: 'Disabled',
              value: 'disabled',
            },
          ]}
          label="Sample views"
          onValueChange={setValue}
          value={value}
        />
      );
    }

    render(<TabsExample />);
    const firstTab = screen.getByRole('tab', { name: 'First' });

    firstTab.focus();
    fireEvent.keyDown(firstTab, { key: 'ArrowRight' });

    expect(screen.getByRole('tab', { name: 'Second' }).getAttribute('aria-selected')).toBe(
      'true',
    );
    expect(screen.getByRole('tabpanel').textContent).toBe('Second panel');
  });

  it('renders semantic table headers and rows', () => {
    render(
      <DataTable
        caption="Synthetic table"
        columns={[
          { header: 'Name', key: 'name', render: (row: { name: string }) => row.name },
        ]}
        getRowKey={(row: { id: string }) => row.id}
        rows={[{ id: 'one', name: 'Synthetic row' }]}
      />,
    );

    expect(screen.getByRole('table', { name: 'Synthetic table' })).toBeTruthy();
    expect(screen.getByRole('columnheader', { name: 'Name' })).toBeTruthy();
    expect(screen.getByRole('cell', { name: 'Synthetic row' })).toBeTruthy();
  });

  it('traps modal focus and closes with Escape', async () => {
    function ModalExample() {
      const [isOpen, setIsOpen] = useState(false);

      return (
        <>
          <Button onClick={() => setIsOpen(true)}>Open dialog</Button>
          <Modal
            isOpen={isOpen}
            onClose={() => setIsOpen(false)}
            title="Sample dialog"
          >
            <Button>Dialog action</Button>
          </Modal>
        </>
      );
    }

    render(<ModalExample />);
    const opener = screen.getByRole('button', { name: 'Open dialog' });
    opener.focus();
    fireEvent.click(opener);

    const dialog = screen.getByRole('dialog', { name: 'Sample dialog' });
    expect(dialog).toBeTruthy();
    expect(dialog.contains(document.activeElement)).toBe(true);

    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true });
    expect(document.activeElement).toBe(
      screen.getByRole('button', { name: 'Dialog action' }),
    );
    fireEvent.keyDown(document, { key: 'Tab' });
    expect(document.activeElement).toBe(
      screen.getByRole('button', { name: 'Close dialog' }),
    );

    fireEvent.keyDown(document, { key: 'Escape' });

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).toBeNull();
    });
    expect(document.activeElement).toBe(opener);
  });
});
