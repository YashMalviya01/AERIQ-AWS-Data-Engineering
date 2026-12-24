/* Isolated browser fixtures only. Never imported by production application code. */
const fs = require('node:fs');
const path = require('node:path');
const fixture = require('./dashboard_snapshot.json');
module.exports = function visualSnapshot() {
  const data = structuredClone(fixture);
  const regions = [...fs.readFileSync(path.join(__dirname, '../../src/ingestion/producer/regions.py'), 'utf8')
    .matchAll(/\{"code": "([^"]+)", "city": "([^"]+)", "lat": ([\d.-]+), "lon": ([\d.-]+)\}/g)]
    .map(([,code, city, lat, lon]) => ({ code, city, lat: Number(lat), lon: Number(lon) }));
  data.generated_at = new Date().toISOString();
  data.data.documentation.availability = Object.fromEntries(['positions', 'trajectories', 'aircraft', 'airports', 'routes'].map(k => [k, 'available']));
  data.data.regions.directory = regions.map(r => ({ region_id:r.code, region_name:`${r.city} International Airport — long published reference label`, city:r.city, country_code:null, continent:null, center_latitude:r.lat, center_longitude:r.lon, is_monitored:true }));
  data.data.radar.airports = regions.map((r,i) => ({ airport_id:i+1, airport_name:data.data.regions.directory[i].region_name, airport_type:'large_airport', iata_code:r.code, icao_code:null, country_code:null, continent:null, municipality:r.city, latitude:r.lat, longitude:r.lon, elevation_ft:10 }));
  data.data.radar.positions = Array.from({length:120}, (_,i) => {
    const r = regions[i%regions.length];
    return { ...fixture.data.radar.positions[0], icao24:(i+1).toString(16).padStart(6,'0'), callsign:`TEST${i+1}`, registration:`TEST-${i+1}`, aircraft_type:i%2?'A320':'B738', region_id:r.code, latitude:r.lat+(Math.floor(i/20)*.08), longitude:r.lon+(Math.floor(i/20)*.08), altitude_ft:i%6?32000:0, on_ground:i%6===0, ground_speed_knots:i%6?420:0, track_degrees:i%2?90:0, vertical_rate_fpm:0 };
  });
  Object.assign(data.data.overview.metrics, {aircraft_observed:120, airborne:100, grounded:20, unknown_status:0, avg_airborne_altitude_ft:32000, avg_ground_speed_knots:350});
  data.data.aircraft.directory = data.data.radar.positions.map(p => ({icao24:p.icao24,registration:p.registration,aircraft_type:p.aircraft_type, first_observed_at:p.observed_at,last_observed_at:p.observed_at, source_observations:1, provider_count:1}));
  data.data.aircraft.types = Array.from({length:25},(_,i)=>({aircraft_type:`TEST-TYPE-${i+1}`,aircraft_count:26-i}));
  data.data.aircraft.type_catalog = data.data.aircraft.types.map(r=>({aircraft_type:r.aircraft_type,type_category:'aircraft'}));
  data.data.traffic.regional = regions.map((r,i)=>({region_id:r.code,snapshot_at:'2026-12-21T09:59:00Z',total_observations:1000+i*10,unique_aircraft:100+i,aircraft_observations:1000+i*10,airborne_observations:900+i*10,ground_aircraft_observations:100,ground_vehicle_observations:0,ground_obstacle_observations:0,unknown_entity_observations:0,avg_airborne_altitude_ft:32000,avg_ground_speed_knots:420}));
  data.data.traffic.daily = regions.map((r,i)=>({traffic_date:'2026-12-21',region_id:r.code,snapshots_collected:1,total_observations:1000+i*10,aircraft_observations:1000+i*10,unique_aircraft_observed:100+i,airborne_observations:900+i*10,ground_aircraft_observations:100}));
  data.data.traffic.hourly = regions.map((r,i)=>({traffic_hour:`2026-12-21T${String(i).padStart(2,'0')}:00:00Z`,region_id:r.code,aircraft_observations:1000+i*10,unique_aircraft:100+i}));
  data.data.radar.routes = regions.map((r,i)=>{const next=regions[(i+1)%regions.length];return{departure_code:r.code,arrival_code:next.code,code_system:'IATA',departure_airport_name:data.data.radar.airports[i].airport_name,arrival_airport_name:data.data.radar.airports[(i+1)%regions.length].airport_name,departure_latitude:r.lat,departure_longitude:r.lon,arrival_latitude:next.lat,arrival_longitude:next.lon,sampled_flight_observations:20,unique_aircraft:10}});
  data.data.radar.trajectories = data.data.radar.positions.slice(0,20).flatMap(p=>[{icao24:p.icao24,observed_at:'2026-12-21T09:58:00Z',latitude:p.latitude-.2,longitude:p.longitude-.3,altitude_ft:p.altitude_ft},{icao24:p.icao24,observed_at:p.observed_at,latitude:p.latitude,longitude:p.longitude,altitude_ft:p.altitude_ft}]);
  data.data.operations.altitude_distribution = [{altitude_band:'below_10000',observation_count:20},{altitude_band:'30000_39999',observation_count:100}];
  data.data.operations.speed_distribution = [{speed_band:'below_100',observation_count:20},{speed_band:'400_499',observation_count:100}];
  data.data.operations.vertical_movement = [{movement:'level',aircraft_count:100},{movement:'ground',aircraft_count:20}];
  data.data.operations.atmospheric_conditions = [{region_id:regions[0].code,observation_count:5,avg_wind_speed_knots:10,avg_outside_air_temperature:-30,avg_total_air_temperature:-20}];
  Object.assign(data.data.overview.coverage,{monitored_regions:20,aircraft_directory_total:120,airport_catalog_total:20,route_total:20,resolved_route_total:20,published_routes:20,published_airports:20,published_positions:120,published_trajectory_points:40,published_aircraft_directory:120,trajectory_point_total:40,aircraft_observation_total:120});
  return data;
};
