import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Gauge } from 'lucide-react';
import { KPICard } from '../components/analytics/KPICard';
import { buildHistoricalTrails, filterHistoricalPoints } from '../lib/historicalTrails';
import type { TrajectoryPoint } from '../types/api';

const point=(id:string,time:number,latitude=0,longitude=0):TrajectoryPoint=>({icao24:id,observed_at:new Date(Date.UTC(2026,11,23,0,0,time)).toISOString(),latitude,longitude,altitude_ft:10000});
describe('centered KPI content',()=>{
  it('orders icon, title, value and supporting content as separate blocks',()=>{
    const view=render(<KPICard icon={Gauge} title="Sample count" value={123456789} unit="observations" comparisonLabel="Published sample"/>);
    const card=view.container.querySelector('.kpi-card')!;
    expect(card.querySelector('.kpi-card__topline')?.firstElementChild?.tagName.toLowerCase()).toBe('svg');
    expect(card.querySelector('.kpi-card__value-row')?.children).toHaveLength(1);
    expect(card.querySelector('.kpi-card__value-row .kpi-card__unit')).toBeNull();
    expect(card.querySelector('.kpi-card__unit')?.previousElementSibling?.className).toBe('kpi-card__value-row');
    expect(screen.getByText('Published sample')).toBeTruthy();
  });
  it('preserves loading and unavailable states without false numerical values',()=>{
    const view=render(<KPICard title="Sample count" value={null} loading/>);
    expect(screen.getByRole('status',{name:'Loading Sample count'})).toBeTruthy();
    view.rerender(<KPICard title="Sample count" value={null} unit="observations"/>);
    expect(screen.getByLabelText('Sample count: unavailable')).toBeTruthy();
    expect(screen.getByText('Unavailable')).toBeTruthy();expect(screen.queryByText('observations')).toBeNull();
  });
});

describe('supported historical observations',()=>{
  it('renders independently of the latest-position set when no filters are active',()=>{
    const points=[point('abc123',0),point('abc123',30,.01,.01)];
    expect(filterHistoricalPoints(points,new Set(['def456']),false)).toEqual(points);
    expect(filterHistoricalPoints(points,new Set(['def456']),true)).toEqual([]);
    expect(buildHistoricalTrails(points,null)).toHaveLength(1);
  });
  it('groups only matching ICAOs, orders chronology and retains original observations',()=>{
    const points=[point('ABC123',60,.02),point('def456',0),point('abc123',0),point('def456',30,.01)];
    const trails=buildHistoricalTrails(points,'abc123');
    expect(trails).toHaveLength(2);
    const selected=trails.find(t=>t.icao24==='ABC123')!;
    expect(selected.selected).toBe(true);expect(selected.points.map(p=>p.lat)).toEqual([0,.02]);
    expect(selected.observations.every(p=>p.icao24.toLowerCase()==='abc123')).toBe(true);
    expect(points[0].observed_at).toContain('00:01:00');
  });
  it('splits time gaps and geographic jumps rather than drawing invented connectors',()=>{
    const points=[point('abc123',0),point('abc123',30,.01),point('abc123',300,.02),point('abc123',330,.03),point('abc123',360,50),point('abc123',390,50.01)];
    const trails=buildHistoricalTrails(points,null);
    expect(trails).toHaveLength(3);
    expect(trails.every(t=>t.observations.length===2)).toBe(true);
  });
  it('does not bridge invalid coordinates or deduplicated observations',()=>{
    const points=[point('abc123',0),point('abc123',30,NaN),point('abc123',60,.01)];
    expect(buildHistoricalTrails(points,null)).toEqual([]);
    expect(buildHistoricalTrails([point('abc123',0),point('abc123',0)],null)).toEqual([]);
    expect(buildHistoricalTrails([point('abc123',0),point('abc123',0,.5),point('abc123',30,.51)],null)).toEqual([]);
    expect(buildHistoricalTrails([{...point('abc123',0),observed_at:'invalid'},point('abc123',30)],null)).toEqual([]);
  });
  it('uses bounded, progressively fading opacity bands and highlights selection',()=>{
    const points=Array.from({length:100},(_,i)=>point('abc123',i*10,i*.001));
    const normal=buildHistoricalTrails(points,null),selected=buildHistoricalTrails(points,'abc123');
    expect(normal).toHaveLength(6);
    const alpha=(color:string)=>Number(color.match(/,([\d.]+)\)$/)?.[1]);
    expect(alpha(normal[0].color)).toBeLessThan(alpha(normal.at(-1)!.color));
    expect(alpha(selected.at(-1)!.color)).toBeGreaterThan(alpha(normal.at(-1)!.color));
    expect(selected.every(t=>t.selected)).toBe(true);
    expect(normal.every(t=>t.points.every(p=>p.alt>0.001))).toBe(true);
  });
});
