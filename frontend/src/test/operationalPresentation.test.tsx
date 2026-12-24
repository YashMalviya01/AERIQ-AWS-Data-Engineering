import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Gauge } from '../components/analytics/Gauge';
import { compareDistributionBands, displayCategory, distributionOrder } from '../charts/distributionFormat';

describe('operational chart presentation', () => {
  it('formats and orders every published altitude category', () => {
    const rows = [...distributionOrder.altitude].reverse();
    expect(rows.sort((a, b) => compareDistributionBands(a, b, 'altitude')).map(displayCategory)).toEqual([
      'Ground', 'Below 10,000', '10,000–19,999', '20,000–29,999', '30,000–39,999', '40,000+', 'Unknown',
    ]);
  });
  it('formats and orders speed categories and retains unrecognized categories', () => {
    const rows: string[] = [...distributionOrder.speed].reverse();
    rows.push('future_band');
    expect(rows.sort((a, b) => compareDistributionBands(a, b, 'speed')).map(displayCategory)).toEqual([
      'Below 100', '100–249', '250–399', '400–499', '500+', 'Unknown', 'Future band',
    ]);
    expect(displayCategory('A320')).toBe('A320');
    expect(displayCategory('level_flight')).toBe('Level flight');
  });
  it('keeps the percentage together with a short label and no outline', () => {
    const view = render(<Gauge value={75} label="Airborne share" unit="%" />);
    expect(screen.getByRole('img', { name: 'Airborne share: 75 %' })).toBeTruthy();
    expect(screen.getByText('75%').tagName).toBe('STRONG');
    expect(view.container.querySelector('.gauge__outline')).toBeNull();
    expect(view.container.querySelectorAll('circle')).toHaveLength(2);
  });
  it('preserves unavailable values without implying zero percent', () => {
    render(<Gauge value={null} label="Airborne share" unit="%" />);
    expect(screen.getByRole('img', { name: 'Airborne share: unavailable' })).toBeTruthy();
    expect(screen.queryByText('0%')).toBeNull();
  });
});
