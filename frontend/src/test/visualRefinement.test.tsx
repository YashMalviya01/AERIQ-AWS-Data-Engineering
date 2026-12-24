import { act, fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GlobeRadar from '../components/radar/GlobeRadar';
import { PipelineArchitecture } from '../components/pipeline/PipelineArchitecture';
import { CategoryBarChart } from '../components/charts/CategoryBarChart';
import { categoryAxisWidth, categoryChartHeight, categoryTickLabel, regionCategory } from '../charts/categoryFormat';
import { declutterAircraft, fitGlobeAltitude, validHeading } from '../lib/radarGeometry';
import { useElementSize } from '../hooks/useElementSize';
import { dashboardSnapshot } from './fixtures';
import type { RegionDirectoryRecord, AirportRecord } from '../types/api';

const harness = vi.hoisted(() => ({
  props: {} as Record<string, unknown>, width: 800, height: 520,
  camera: {lat:18,lng:10,altitude:1.65}, deferCamera:false, pointOfView:vi.fn(),
  controls: {autoRotate:false,autoRotateSpeed:0,enableZoom:true,enableRotate:true,enablePan:false,enableDamping:true,minDistance:125,maxDistance:700},
  pause:vi.fn(), resume:vi.fn(), pixelRatio:vi.fn(),
  observers: [] as Array<{ notify: () => void; disconnect: ReturnType<typeof vi.fn> }>,
  visibility: [] as Array<(entries: Array<{isIntersecting:boolean}>) => void>,
}));
vi.mock('react-globe.gl', async () => {
  const {forwardRef,useImperativeHandle,useEffect} = await import('react');
  return { default: forwardRef(function MockGlobe(props: Record<string,unknown>, ref) {
    harness.props=props;
    useImperativeHandle(ref,()=>({pointOfView:harness.pointOfView,controls:()=>harness.controls,pauseAnimation:harness.pause,resumeAnimation:harness.resume,renderer:()=>({setPixelRatio:harness.pixelRatio})}));
    useEffect(()=>{(props.onGlobeReady as () => void)();},[]);
    return <div data-testid="globe-engine"/>;
  })};
});

beforeEach(() => {
  harness.width=800;harness.height=520;harness.deferCamera=false;harness.observers=[];harness.visibility=[];
  harness.pointOfView.mockReset();harness.pause.mockReset();harness.resume.mockReset();
  harness.pointOfView.mockImplementation((point?:typeof harness.camera,duration?:number)=>{if(point&&(!harness.deferCamera||!duration))harness.camera=point;return harness.camera;});
  vi.spyOn(HTMLElement.prototype,'getBoundingClientRect').mockImplementation(function(this: HTMLElement) {
    const index=Number(this.parentElement?.getAttribute('data-test-index') ?? 0);
    return {x:0,y:0,width:this.classList.contains('architecture__route-marker')?34:harness.width,height:this.classList.contains('architecture__route-marker')?34:harness.height,left:0,top:index*80,right:harness.width,bottom:index*80+34,toJSON:()=>({})};
  });
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback:()=>void){harness.observers.push({notify:callback,disconnect:this.disconnect});}
    observe=vi.fn();disconnect=vi.fn();unobserve=vi.fn();
  });
  vi.stubGlobal('IntersectionObserver', class {
    constructor(callback:(entries:Array<{isIntersecting:boolean}>)=>void){harness.visibility.push(callback);}
    observe=vi.fn();disconnect=vi.fn();unobserve=vi.fn();
  });
});
const base=dashboardSnapshot.data.radar.positions[0];
const layers={markers:true,trails:false,routes:false,airports:false,density:false,labels:false};
const props=()=>({cameraPreset:'global' as const,layers,positions:[base],airports:[],routes:[],trajectories:[],selectedIcao24:null,onSelectAircraft:vi.fn(),onSelectAirport:vi.fn(),reducedMotion:false});

describe('Batch 5B globe',()=>{
  it('passes measured dimensions to the same renderer and disconnects observers',()=>{
    const view=render(<GlobeRadar {...props()}/>);
    expect(harness.props.width).toBe(800);expect(harness.props.height).toBe(520);
    act(()=>{harness.width=320;harness.height=340;harness.observers.forEach(o=>o.notify());});
    expect(harness.props.width).toBe(320);expect(harness.props.height).toBe(340);
    view.unmount();expect(harness.observers.every(o=>o.disconnect.mock.calls.length)).toBe(true);
  });
  it('resets an already-global preset using a new reset request',()=>{
    const p=props();const view=render(<GlobeRadar {...p} resetRequest={0}/>);
    harness.camera={lat:60,lng:-90,altitude:2};harness.pointOfView.mockClear();
    view.rerender(<GlobeRadar {...p} resetRequest={1}/>);
    expect(harness.pointOfView).toHaveBeenCalledWith(expect.objectContaining({lat:18,lng:10}),700);
  });
  it('does not let a size effect cancel a geographic-preset reset transition',()=>{
    const p=props();const view=render(<GlobeRadar {...p} cameraPreset="asia"/>);
    harness.camera={lat:25,lng:105,altitude:1.25};harness.deferCamera=true;
    harness.pointOfView.mockClear();
    view.rerender(<GlobeRadar {...p} cameraPreset="global" resetRequest={1}/>);
    const moves=harness.pointOfView.mock.calls.filter(([point])=>point);
    expect(moves.at(-1)?.[0]).toEqual(expect.objectContaining({lat:18,lng:10}));
    expect(moves).toHaveLength(1);
  });
  it('uses actual positions in a supported density layer and respects layer visibility',()=>{
    const p=props();const view=render(<GlobeRadar {...p} layers={{...layers,markers:false,density:true}}/>);
    expect(harness.props.hexBinPointsData).toEqual([base]);expect(harness.props.customLayerData).toBeUndefined();
    expect(harness.props.htmlElementsData).toEqual([]);
    view.rerender(<GlobeRadar {...p} layers={{...layers,density:false}}/>);
    expect(harness.props.hexBinPointsData).toEqual([]);
  });
  it('keeps the selected aircraft, supports keyboard buttons and valid headings only',()=>{
    const onSelect=vi.fn();const position={...base,icao24:'abc123',callsign:'<test>',track_degrees:90};
    render(<GlobeRadar {...props()} positions={[position]} selectedIcao24="abc123" onSelectAircraft={onSelect}/>);
    const marker=(harness.props.htmlElementsData as unknown[])[0];
    const button=(harness.props.htmlElement as (datum:unknown)=>HTMLButtonElement)(marker);
    expect(button.className).toContain('selected');expect(button.querySelector('svg')?.style.transform).toBe('rotate(90deg)');
    expect(button.querySelector('test')).toBeNull();button.click();expect(onSelect).toHaveBeenCalledWith('abc123');
    expect(harness.pointOfView).toHaveBeenCalledWith(expect.objectContaining({lat:position.latitude,lng:position.longitude}),900);
  });
  it('keeps historical trajectories separate from airport connections',()=>{
    const p=props();
    const points=[{icao24:base.icao24,observed_at:'2026-12-21T09:58:00Z',latitude:0,longitude:0,altitude_ft:10000},{icao24:base.icao24,observed_at:'2026-12-21T09:59:00Z',latitude:.01,longitude:.01,altitude_ft:10000}];
    const route={departure_code:'AAA',arrival_code:'BBB',code_system:'IATA',departure_airport_name:null,arrival_airport_name:null,departure_latitude:0,departure_longitude:0,arrival_latitude:1,arrival_longitude:1,sampled_flight_observations:2,unique_aircraft:1};
    const view=render(<GlobeRadar {...p} trajectories={points} routes={[route]} layers={{...layers,trails:true}}/>);
    expect(harness.props.pathsData).toHaveLength(1);expect(harness.props.arcsData).toEqual([]);
    view.rerender(<GlobeRadar {...p} trajectories={points} routes={[route]} layers={{...layers,routes:true}}/>);
    expect(harness.props.arcsData).toHaveLength(1);expect(harness.props.pathsData).toEqual([]);
  });
  it('pauses its animation engine offscreen and resumes on return',()=>{
    render(<GlobeRadar {...props()}/>);
    act(()=>harness.visibility.forEach(callback=>callback([{isIntersecting:false}])));
    expect(harness.pause).toHaveBeenCalled();
    act(()=>harness.visibility.forEach(callback=>callback([{isIntersecting:true}])));
    expect(harness.resume).toHaveBeenCalled();
  });
  it('uses immediate camera changes for reduced motion and never auto-rotates',()=>{
    render(<GlobeRadar {...props()} reducedMotion/>);
    expect(harness.pointOfView).toHaveBeenCalledWith(expect.objectContaining({lat:18}),0);
    expect(harness.controls.autoRotate).toBe(false);expect(harness.controls.enableDamping).toBe(false);
  });
  it('declutters at different zoom levels without losing selection or changing input counts',()=>{
    const rows=Array.from({length:1205},(_,index)=>({...base,icao24:index.toString(16).padStart(6,'0'),latitude:index*.0001}));
    expect(declutterAircraft(rows,0,rows[1204].icao24)).toContain(rows[1204]);
    expect(rows).toHaveLength(1205);
    const spaced=[{...base,latitude:1},{...base,latitude:2}];
    expect(declutterAircraft(spaced,2,null).length).toBeGreaterThan(declutterAircraft(spaced,0,null).length);
    expect(validHeading(-1)).toBe(false);expect(validHeading(null)).toBe(false);expect(validHeading(360)).toBe(true);
    expect(fitGlobeAltitude(240,340)).toBeGreaterThan(fitGlobeAltitude(900,600));
  });
});

describe('readable category charts',()=>{
  it('uses verified metadata, preserving full names and refusing unsupported IATA mappings',()=>{
    const region={region_id:'LHR',region_name:'London Heathrow International Airport',city:'London'} as RegionDirectoryRecord;
    const airport={iata_code:'LHR',municipality:'London',airport_name:region.region_name} as AirportRecord;
    expect(regionCategory('LHR',[region],[airport]).label).toBe('London (LHR)');
    expect(regionCategory('LHR',[region],[]).label).toBe('London');
    expect(regionCategory('unknown',[],[]).label).toBe('unknown');
    expect(regionCategory('LHR',[region],[airport]).fullLabel).toContain(region.region_name);
    expect(categoryChartHeight(20)).toBe(724);expect(categoryAxisWidth(320)).toBe(108);
    expect(categoryTickLabel('Dallas-Fort Worth (DFW)',108)).toMatch(/… \(DFW\)$/);
  });
  it('labels ranking explicitly and exposes every category with full values',()=>{
    const rows=Array.from({length:25},(_,index)=>({label:`Type ${index}`,fullLabel:`Full aircraft type ${index}`,value:index}));
    render(<CategoryBarChart label="Test ranking" unit="aircraft" rows={rows} series={[{key:'value',name:'Count'}]}/>);
    expect(screen.getByText(/Ranking view/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button',{name:'Explore all 25 categories'}));
    expect(screen.getByText('All 25 categories')).toBeTruthy();
    fireEvent.click(screen.getByRole('button',{name:'Explore accessible values'}));
    expect(screen.getByText('Full aircraft type 24')).toBeTruthy();expect(screen.getByText('Count (aircraft)')).toBeTruthy();
  });
  it('supports an initially unmeasurable container becoming visible',()=>{
    harness.width=0;harness.height=0;
    function Measure(){const size=useElementSize<HTMLDivElement>();return <div ref={size.ref}>{size.width}</div>}
    render(<Measure/>);expect(screen.getByText('0')).toBeTruthy();
    act(()=>{harness.width=390;harness.observers.forEach(o=>o.notify());});expect(screen.getByText('390')).toBeTruthy();
  });
});

describe('architecture flow',()=>{
  it('preserves service details and separates illustrative flow from real execution',()=>{
    render(<PipelineArchitecture latestExecution={{execution_id:'test',status:'RUNNING',started_at:null,completed_at:null,duration_seconds:null}}/>);
    expect(screen.getByText(/dots do not indicate actual pipeline stage progress/)).toBeTruthy();
    expect(screen.getByText('Overall execution active')).toBeTruthy();
    expect(screen.getByRole('list',{name:'AERIQ data pipeline'}).querySelectorAll('li')).toHaveLength(13);
    const architecture=document.querySelector('.architecture')!;
    act(()=>harness.visibility.forEach(callback=>callback([{isIntersecting:false}])));
    expect(architecture.getAttribute('data-flow-active')).toBe('false');
  });
});
