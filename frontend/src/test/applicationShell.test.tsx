import type { ReactElement } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render as renderWithoutQuery, screen, waitFor } from '@testing-library/react';
import { createMemoryRouter, MemoryRouter, RouterProvider } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createQueryClient } from '../api/queryClient';
import { App } from '../app/App';
import { PAGE_ROUTES } from '../config/routes';

const motionHarness = vi.hoisted(() => ({
  animate: vi.fn(),
  reducedMotion: false,
  scope: { current: null as HTMLElement | null },
}));

vi.mock('motion/react', async (importOriginal) => {
  const actual = await importOriginal<typeof import('motion/react')>();
  return {
    ...actual,
    useAnimate: () => [motionHarness.scope, motionHarness.animate],
    useReducedMotion: () => motionHarness.reducedMotion,
  };
});

vi.mock('../api/queries', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/queries')>();
  const { ApiClientError: ClientError } =
    await vi.importActual<typeof import('../api/client')>('../api/client');
  return {
    ...actual,
    useApiHealth: () => ({
      isPending: false,
      data: undefined,
      error: new ClientError('API base URL is not configured.', 'configuration'),
    }),
    useDashboardSnapshot: () => ({
      isPending: false,
      isFetching: false,
      isRefetchError: false,
      data: undefined,
      error: new ClientError(
        'Dashboard has not been published.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      ),
      refetch: vi.fn(),
    }),
    useLatestPipelineExecution: () => ({
      isPending: false,
      data: undefined,
      error: new ClientError('Pipeline is unavailable.', 'configuration'),
    }),
  };
});

function resolvedAnimation() {
  const animation = Promise.resolve() as Promise<void> & { stop: () => void };
  animation.stop = vi.fn();
  return animation;
}

function render(ui: ReactElement) {
  return renderWithoutQuery(
    <QueryClientProvider client={createQueryClient()}>{ui}</QueryClientProvider>,
  );
}

function expectRunwayStatus(label: string) {
  expect(
    screen.getAllByRole('status').some((status) => status.textContent === label),
  ).toBe(true);
}

describe('AERIQ application shell', () => {
  beforeEach(() => {
    motionHarness.reducedMotion = false;
    motionHarness.animate.mockReset();
    motionHarness.animate.mockImplementation(resolvedAnimation);
  });

  it('loads each centralized route directly with its matching title', async () => {
    for (const page of PAGE_ROUTES) {
      const view = render(
        <MemoryRouter initialEntries={[page.path]}>
          <App />
        </MemoryRouter>,
      );

      expect(
        await screen.findByRole('heading', { level: 1, name: page.name }),
      ).toBeTruthy();
      expect(screen.getByText(page.description)).toBeTruthy();
      view.unmount();
    }
  });

  it('highlights the current destination and applies its page accent', () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/regions']}>
        <App />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('link', { name: 'Regional Intelligence' }).getAttribute(
        'aria-current',
      ),
    ).toBe('page');
    expect(container.querySelector('.app-shell')?.getAttribute('data-page-accent')).toBe(
      'regional-intelligence',
    );
    expect(
      screen.getByRole('link', { name: 'Global Overview' }).hasAttribute(
        'aria-current',
      ),
    ).toBe(false);
  });

  it('groups header status and action controls without desktop branding duplication', () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/regions']}>
        <App />
      </MemoryRouter>,
    );
    const header = container.querySelector('.app-header');
    const sidebar = container.querySelector('.app-sidebar');

    expect(header?.querySelector('.app-header__status-group')?.children.length).toBe(3);
    expect(header?.querySelector('.app-header__action-group')).toBeTruthy();
    expect(header?.querySelector('.app-header__brand')).toBeTruthy();
    expect(sidebar?.querySelector('.runway-brand')).toBeTruthy();
    expect(
      screen.getByRole('link', { name: 'Regional Intelligence' }).textContent,
    ).toContain('Regional Intelligence');
    expect(
      screen.getByRole('link', { name: 'Operational Intelligence' }).textContent,
    ).toContain('Operational Intelligence');
  });

  it('shows explicit unavailable states rather than fabricated connection status', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByText('API CONNECTIVITY')).toBeTruthy();
    expect(screen.getAllByText('UNAVAILABLE').length).toBeGreaterThan(0);
    expect(screen.getByText('PUBLIC VIEWER')).toBeTruthy();
    expect(
      screen.getByRole('button', {
        name: 'Administrator sign-in not configured',
      }).hasAttribute('disabled'),
    ).toBe(true);
    expectRunwayStatus('ARRIVED AT DESTINATION');
  });

  it('opens and closes the mobile navigation accessibly', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    const menuButton = screen.getByRole('button', {
      name: 'Open navigation menu',
    });
    fireEvent.click(menuButton);
    expect(menuButton.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByRole('navigation', { name: 'Runway destinations' })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Close navigation' }));
    expect(menuButton.getAttribute('aria-expanded')).toBe('false');
  });

  it('closes the mobile navigation with Escape and restores focus to its trigger', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    const menuButton = screen.getByRole('button', {
      name: 'Open navigation menu',
    });
    fireEvent.click(menuButton);
    fireEvent.keyDown(window, { key: 'Escape' });

    expect(menuButton.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(menuButton);
  });

  it('navigates immediately with reduced motion and skips timed movement', async () => {
    motionHarness.reducedMotion = true;
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('link', { name: 'Flight Radar' }));

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Flight Radar' }),
    ).toBeTruthy();
    await waitFor(() => {
      expect(
        screen.getByRole('link', { name: 'Flight Radar' }).getAttribute(
          'aria-current',
        ),
      ).toBe('page');
    });
    expect(motionHarness.animate.mock.calls.every((call) => call[2].duration === 0)).toBe(
      true,
    );
    expectRunwayStatus('ARRIVED AT DESTINATION');
  });

  it('blocks overlapping navigation clicks while an aircraft movement is active', async () => {
    let finishAnimation: (() => void) | undefined;
    motionHarness.animate.mockImplementation(() => {
      const animation = new Promise<void>((resolve) => {
        finishAnimation = resolve;
      }) as Promise<void> & { stop: () => void };
      animation.stop = () => finishAnimation?.();
      return animation;
    });

    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('link', { name: 'Flight Manual' }));
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Flight Manual' }),
    ).toBeTruthy();
    await waitFor(() => {
      expectRunwayStatus('ROTATING FOR DEPARTURE');
    });

    fireEvent.click(screen.getByRole('link', { name: 'Flight Radar' }));
    expect(screen.getByRole('heading', { level: 1, name: 'Flight Manual' })).toBeTruthy();
    finishAnimation?.();
  });

  it('synchronizes active route and aircraft position with browser history changes', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <App /> }],
      { initialEntries: ['/'] },
    );
    const { container } = render(<RouterProvider router={router} />);

    await router.navigate('/manual');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Flight Manual' }),
    ).toBeTruthy();
    await waitFor(() => {
      expect(
        screen.getByRole('link', { name: 'Flight Manual' }).getAttribute(
          'aria-current',
        ),
      ).toBe('page');
      expect(
        container.querySelector('.runway-aircraft-position')?.getAttribute(
          'data-destination-index',
        ),
      ).toBe('7');
    });

    await router.navigate(-1);
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Global Overview' }),
    ).toBeTruthy();
    await waitFor(() => {
      expect(
        container.querySelector('.runway-aircraft-position')?.getAttribute(
          'data-destination-index',
        ),
      ).toBe('0');
    });

    await router.navigate(1);
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Flight Manual' }),
    ).toBeTruthy();
    await waitFor(() => {
      expect(
        container.querySelector('.runway-aircraft-position')?.getAttribute(
          'data-destination-index',
        ),
      ).toBe('7');
    });
  });

  it('animates the aircraft to the selected runway destination', async () => {
    const { container } = render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('link', { name: 'Aircraft Explorer' }));

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Aircraft Explorer' }),
    ).toBeTruthy();
    await waitFor(() => {
      expect(
        container.querySelector('.runway-aircraft-position')?.getAttribute(
          'data-destination-index',
        ),
      ).toBe('2');
      expectRunwayStatus('ARRIVED AT DESTINATION');
    });
  });
  it('captures takeoff geometry before a mobile navigation menu closes', async () => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function(this: Element) {
      const open = this.closest('.app-sidebar')?.classList.contains('app-sidebar--open');
      return { x:0,y:0,left:0,top:0,right:40,bottom:open?64:0,width:40,height:open?64:0,toJSON:()=>({}) };
    });
    const view = render(<MemoryRouter initialEntries={['/manual']}><App /></MemoryRouter>);
    fireEvent.click(screen.getByRole('button', { name:'Open navigation menu' }));
    fireEvent.click(screen.getByRole('link', { name:'Global Overview' }));
    await waitFor(() => {
      expect(motionHarness.animate.mock.calls.some(([,values]) => values.y === -33 && values.opacity === 0)).toBe(true);
    });
    expect(screen.queryByRole('button', { name:'Close navigation' })).toBeNull();
    view.unmount();
  });

});
