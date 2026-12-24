import { act, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AIRCRAFT_STATUS_COLORS, aircraftStatusData } from '../charts/aircraftStatus';
import { AircraftStatusDonut } from '../components/charts/AircraftStatusDonut';
import { AnalyticalGrid, analyticalRowSpan } from '../components/charts/AnalyticalGrid';
import { dashboardSnapshot } from './fixtures';

const metrics=dashboardSnapshot.data.overview.metrics;
describe('aircraft status presentation',()=>{
  it('keeps colors attached to status when earlier slices have zero counts',()=>{
    const result=aircraftStatusData({...metrics,aircraft_observed:4,airborne:0,grounded:0,unknown_status:4})!;
    expect(result.rows.find(row=>row.count>0)?.color).toBe('#667580');
    expect(AIRCRAFT_STATUS_COLORS).toEqual({airborne:'#4B9876',grounded:'#FFAD00',unknown:'#667580'});
  });
  it('uses published totals and accurate proportions without inventing counts',()=>{
    const result=aircraftStatusData({...metrics,aircraft_observed:20,airborne:10,grounded:7,unknown_status:3})!;
    expect(result.total).toBe(20);expect(result.rows.map(row=>row.percentage)).toEqual([50,35,15]);
    expect(aircraftStatusData({...metrics,aircraft_observed:null,airborne:null,grounded:null,unknown_status:null})).toBeNull();
    expect(aircraftStatusData({...metrics,aircraft_observed:20})).toBeNull();
  });
  it('keeps zero observations separate from unavailable data and undefined percentages',()=>{
    const zero={...metrics,aircraft_observed:0,airborne:0,grounded:0,unknown_status:0};
    expect(aircraftStatusData(zero)?.rows.every(row=>row.percentage===null)).toBe(true);
    const view=render(<AircraftStatusDonut metrics={zero}/>);
    expect(screen.getByLabelText('Total observed aircraft: 0')).toBeTruthy();
    expect(screen.getByText(/percentages are undefined/)).toBeTruthy();
    view.rerender(<AircraftStatusDonut metrics={undefined}/>);
    expect(screen.getByText('Aircraft status unavailable')).toBeTruthy();
    expect(screen.queryByLabelText('Total observed aircraft: 0')).toBeNull();
  });
  it('exposes each count and percentage in an accessible legend and the total in its center',()=>{
    render(<AircraftStatusDonut metrics={{...metrics,aircraft_observed:20,airborne:10,grounded:7,unknown_status:3}}/>);
    expect(screen.getByLabelText('Total observed aircraft: 20')).toBeTruthy();
    const legend=screen.getByRole('list',{name:'Aircraft status counts and percentages'});
    expect(legend.textContent).toContain('Airborne10 (50%)');expect(legend.textContent).toContain('Grounded7 (35%)');expect(legend.textContent).toContain('Unknown status3 (15%)');
  });
});

describe('independent analytical card heights',()=>{
  let resize:(entries:Array<{target:Element}>)=>void;
  const disconnect=vi.fn();let height=400;
  beforeEach(()=>{
    disconnect.mockReset();height=400;
    vi.spyOn(HTMLElement.prototype,'getBoundingClientRect').mockImplementation(()=>({height,width:500,x:0,y:0,top:0,left:0,right:500,bottom:height,toJSON:()=>({})}));
    vi.stubGlobal('ResizeObserver',class{constructor(callback:(entries:Array<{target:Element}>)=>void){resize=callback}observe=vi.fn();unobserve=vi.fn();disconnect=disconnect});
  });
  it('measures content independently and responds to changed card heights',()=>{
    expect(analyticalRowSpan(400)).toBe(104);expect(analyticalRowSpan(800)).toBe(204);
    const view=render(<AnalyticalGrid><article>Short</article><article>Tall</article></AnalyticalGrid>);
    expect(view.container.querySelector('.analytical-grid__item')?.getAttribute('style')).toContain('span 104');
    // A real observer reports only the changed card, leaving its neighbor intact.
    const changed=view.container.querySelectorAll('.analytical-grid__measure')[1];
    height=800;
    act(()=>resize([{target:changed}]));
    const items=view.container.querySelectorAll('.analytical-grid__item');
    expect(items[0].getAttribute('style')).toContain('span 104');
    expect(items[1].getAttribute('style')).toContain('span 204');
    view.unmount();expect(disconnect).toHaveBeenCalled();
  });
  it('preserves source and keyboard order without adding focusable wrappers',()=>{
    const view=render(<AnalyticalGrid><button>First chart action</button><button>Second chart action</button><button>Third chart action</button></AnalyticalGrid>);
    expect(screen.getAllByRole('button').map(node=>node.textContent)).toEqual(['First chart action','Second chart action','Third chart action']);
    expect(view.container.querySelectorAll('.analytical-grid__item[tabindex]')).toHaveLength(0);
  });
});
