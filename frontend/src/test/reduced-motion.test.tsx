import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

vi.mock('motion/react', async (importOriginal) => {
  const original = await importOriginal<typeof import('motion/react')>();

  return {
    ...original,
    useReducedMotion: () => true,
  };
});

import { AnimatedNumber } from '../components/analytics/AnimatedNumber';

describe('reduced motion preference', () => {
  it('shows the final number without a count-up animation', async () => {
    render(
      <AnimatedNumber
        formatter={(value) => Math.round(value).toLocaleString('en-US')}
        value={1234}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText('1,234')).toBeTruthy();
    });
  });
});
