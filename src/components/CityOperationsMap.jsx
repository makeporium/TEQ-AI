import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, Polyline } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import {
  TrafficVehiclesLayer,
  TrafficSignalsLayer
} from './TrafficMapLayers';
import { useTrafficVehicles } from '../hooks/useTrafficVehicles';

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

const createIncidentIcon = (_isMajor = false, isSelected = false) => {
  const color = isSelected ? '#0284c7' : '#c92a2a';
  const pulseColor = isSelected ? 'rgba(2, 132, 199, 0.45)' : 'rgba(201, 42, 42, 0.25)';
  return new L.DivIcon({
    className: 'custom-map-pin',
    html: `
      <div style="position:relative; width:${isSelected ? '32px' : '26px'}; height:${isSelected ? '32px' : '26px'}; display:flex; align-items:center; justify-content:center;">
        <div style="position:absolute; width:100%; height:100%; border-radius:50%; background:${pulseColor}; animation: soft-pulse 1.5s infinite;"></div>
        <div style="width:${isSelected ? '18px' : '14px'}; height:${isSelected ? '18px' : '14px'}; background:${color}; border:2px solid #ffffff; border-radius:50%; box-shadow:0 1px 5px rgba(0,0,0,0.4); z-index:2; display:flex; align-items:center; justify-content:center; color:#ffffff; font-size:10px; font-weight:bold;">${isSelected ? '★' : ''}</div>
      </div>
    `,
    iconSize: isSelected ? [32, 32] : [26, 26],
    iconAnchor: isSelected ? [16, 16] : [13, 13]
  });
};

const createAmbulanceIcon = (id, eta, isDispatched = false) => {
  return new L.DivIcon({
    className: 'custom-amb-pin',
    html: `
      <div style="display:flex; align-items:center; gap:2px; background:${isDispatched ? '#0284c7' : '#15803d'}; color:#ffffff; padding:2px 5px; border-radius:3px; border:1px solid #ffffff; box-shadow:0 2px 5px rgba(0,0,0,0.25); font-family:'JetBrains Mono',monospace; font-size:10px; font-weight:bold; white-space:nowrap;">
        <span>🚑</span>
        <span>${id}</span>
        ${eta ? `<span style="background:rgba(0,0,0,0.25); padding:1px 3px; border-radius:2px; font-size:9px;">${eta}</span>` : ''}
      </div>
    `,
    iconSize: [60, 22],
    iconAnchor: [30, 11]
  });
};

const createHospitalIcon = (name) => {
  return new L.DivIcon({
    className: 'custom-hosp-pin',
    html: `
      <div style="display:flex; align-items:center; gap:3px; background:#14171a; color:#ffffff; padding:2px 6px; border-radius:3px; border:1px solid #ffffff; box-shadow:0 1px 4px rgba(0,0,0,0.3); font-family:'JetBrains Mono',monospace; font-size:10px; font-weight:bold;">
        <span style="color:#ef4444;">H</span>
        <span>${name}</span>
      </div>
    `,
    iconSize: [65, 20],
    iconAnchor: [32, 10]
  });
};

const buildSvgPath = (points, key) => {
  if (!points || points.length === 0) return '';
  return points
    .map((pt, idx) => {
      const x = 30 + idx * (460 / Math.max(1, points.length - 1));
      const y = 75 - (Math.min(100, Math.max(0, pt[key] ?? 40)) / 100) * 60;
      return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');
};

const createCameraIcon = (cam) => {
  const bg = cam.collision_flag ? '#c92a2a' : (cam.active ? '#7c3aed' : '#334155');
  return new L.DivIcon({
    className: 'custom-cam-pin',
    html: `
      <div style="display:flex; align-items:center; gap:3px; background:${bg}; color:#ffffff; padding:2px 6px; border-radius:3px; border:1px solid #ffffff; box-shadow:0 1px 4px rgba(0,0,0,0.35); font-family:'JetBrains Mono',monospace; font-size:9px; font-weight:bold; white-space:nowrap;">
        <span>📹</span>
        <span>${cam.camera_id?.replace('CAM-DEL-', 'CAM-') || 'CAM'}</span>
        ${cam.active ? `<span style="background:rgba(255,255,255,0.22); padding:0 3px; border-radius:2px;">LIVE ${cam.vehicles_detected ?? 0}v</span>` : ''}
      </div>
    `,
    iconSize: [78, 20],
    iconAnchor: [39, 10]
  });
};

const CityOperationsMap = ({
  ambulances = [],
  incidents = [],
  cameras = [],
  trafficSignals = [],
  corridorRoadPaths = [],
  selectedIncidentId = null,
  onSelectIncident = null,
  onSelectCamera = null,
  onInspectNode = null,
  onSignalOverride = null,
  activeDiversion = null,
  corridorDelays = [],
  predictionCurve = [],
  speedMultiplier = 1
}) => {
  const [layers, setLayers] = useState({
    cars: true,
    signals: true,
    incidents: true,
    cameras: true,
    fleet: true,
    traffic: true,
    diversion: true
  });
  const [legendOpen, setLegendOpen] = useState(true);

  const { vehicles, stats: flowStats, effectiveCorridors, effectiveSignals } = useTrafficVehicles({
    corridorRoadPaths,
    activeDiversion,
    trafficSignals,
    incidents,
    corridorDelays,
    speedMultiplier,
    enabled: layers.cars
  });

  const toggleLayer = (key) => {
    setLayers(prev => ({ ...prev, [key]: !prev[key] }));
  };

  const defaultCenter = [28.6139, 77.2150];
  const hasRealDiversion = Boolean(activeDiversion?.polyline && activeDiversion.polyline.length > 1);

  const curveData = predictionCurve && predictionCurve.length > 1
    ? predictionCurve
    : [
        { label: 'Now', baseline: 35, no_diversion: 35, with_diversion: 35 },
        { label: '10m', baseline: 35, no_diversion: 42, with_diversion: 32 },
        { label: '20m', baseline: 35, no_diversion: 50, with_diversion: 34 },
        { label: '30m', baseline: 35, no_diversion: 48, with_diversion: 30 },
        { label: '40m', baseline: 35, no_diversion: 40, with_diversion: 26 },
        { label: '50m', baseline: 35, no_diversion: 35, with_diversion: 23 },
        { label: '60m', baseline: 35, no_diversion: 32, with_diversion: 20 }
      ];

  const pathBaseline = buildSvgPath(curveData, 'baseline');
  const pathCongestion = buildSvgPath(curveData, 'no_diversion');
  const pathDiversion = buildSvgPath(curveData, 'with_diversion');

  return (
    <div className="arch-panel rounded-none border border-[#c8c5b8] flex flex-col h-full bg-[#fcfbf9] overflow-hidden">
      {/* Panel Top Header */}
      <div className="p-3 border-b border-[#dad7cb] flex flex-wrap items-center justify-between gap-3 bg-[#f4f3ee]">
        <div className="flex items-center gap-2">
          <span className="arch-header-badge">02</span>
          <div>
            <h2 className="text-xs font-bold font-mono uppercase tracking-wider text-[#14171a]">
              CITY OPERATIONS MAP
            </h2>
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-[10px] font-mono flex-wrap">
          {[
            { key: 'cars', label: 'TRAFFIC CARS' },
            { key: 'signals', label: 'SIGNALS' },
            { key: 'incidents', label: 'INCIDENTS' },
            { key: 'cameras', label: 'CCTV NODES' },
            { key: 'fleet', label: 'AMBULANCES' },
            { key: 'traffic', label: 'CORRIDOR HEAT' },
            { key: 'diversion', label: 'OSM DIVERSION' }
          ].map(item => (
            <button
              key={item.key}
              onClick={() => toggleLayer(item.key)}
              className={`px-2 py-0.5 rounded border transition-all font-semibold ${
                layers[item.key]
                  ? 'bg-[#14171a] text-white border-[#14171a]'
                  : 'bg-[#f7f6f2] text-[#666d7a] border-[#d2cfc3] hover:bg-[#eae8df]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Map Container */}
      <div className="relative flex-1 min-h-[380px] w-full">
        {/* Live Traffic Flow Counters HUD (top-left, always visible above the fold) */}
        {layers.cars && (
          <div className="absolute top-2.5 left-2.5 z-[1000] pointer-events-none bg-[#14171a]/92 text-white border border-[#333842] px-2.5 py-1.5 rounded shadow-md font-mono text-[9.5px] flex flex-wrap items-center gap-2">
            <span className="font-bold text-cyan-300">{flowStats.total} CARS</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#0284c7] border border-white/70" /> Free {flowStats.freeFlow}</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#f59e0b] border border-white/70" /> @Red {flowStats.signalRed}</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#dc2626] border border-white/70" /> Jam {flowStats.congested}</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-[#16a34a] border border-white/70" /> Diverted {flowStats.diverted}</span>
          </div>
        )}

        {/* Scale & Compass HUD (bottom-right, clear of top-left HUD & AMB-05) */}
        <div className="absolute bottom-2.5 right-2.5 z-[1000] pointer-events-none bg-[#ffffff]/90 border border-[#d2cfc3] px-2 py-1 rounded shadow-sm flex items-center gap-3 font-mono text-[9.5px] text-[#14171a]">
          <div className="flex items-center gap-1">
            <span className="font-bold">N</span>
            <span className="text-xs">↑</span>
          </div>
          <div className="border-l border-[#d2cfc3] pl-2 flex items-center gap-1.5">
            <span>0</span>
            <div className="w-8 h-1 bg-[#14171a]" />
            <span>2.5</span>
            <div className="w-8 h-1 bg-[#5c6370]" />
            <span>5 km</span>
          </div>
        </div>

        {/* Complete Dot Color & Symbol Legend */}
        <div className="absolute top-2.5 right-2.5 z-[1000] bg-[#ffffff]/95 border border-[#c8c5b8] rounded shadow-md font-mono text-[8.5px] text-[#14171a] max-w-[260px]">
          <button
            onClick={() => setLegendOpen(prev => !prev)}
            className="w-full px-2.5 py-1 bg-[#f4f3ee] hover:bg-[#e5e2d6] border-b border-[#dad7cb] flex items-center justify-between gap-2 font-bold text-[9px] uppercase tracking-wider rounded-t"
          >
            <span>MAP LEGEND &amp; DOT COLORS</span>
            <span>{legendOpen ? '▾' : '▸'}</span>
          </button>

          {legendOpen && (
            <div className="p-2 space-y-1.5 leading-tight">
              <div className="text-[8px] font-bold text-[#5c6370] uppercase">Moving Traffic Car Dots ({flowStats.total})</div>
              <div className="grid grid-cols-1 gap-0.5">
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#0284c7] border border-[#0f172a] shrink-0" />
                  <span><strong>Blue:</strong> Free-flow (35–50 km/h -&gt; LSTM)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b] border border-[#0f172a] shrink-0" />
                  <span><strong>Amber:</strong> Stopped @ RED Signal (adds drag)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#dc2626] border border-[#0f172a] shrink-0" />
                  <span><strong>Red:</strong> Crash jam (&lt;550m -&gt; Severity + Dijkstra)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#16a34a] border border-[#0f172a] shrink-0" />
                  <span><strong>Green:</strong> Diverted via OSM bypass (affected corridors)</span>
                </div>
              </div>

              <div className="border-t border-[#eceae0] pt-1 text-[8px] font-bold text-[#5c6370] uppercase">Signals, Nodes &amp; Routes</div>
              <div className="grid grid-cols-1 gap-1">
                <div className="flex items-center gap-1.5">
                  <span className="px-1 py-0.2 bg-[#14171a] text-white rounded text-[7px] font-bold inline-flex items-center gap-0.5 shrink-0 border border-[#334155]">
                    <span>NS</span><span className="w-1.5 h-1.5 rounded-full bg-[#22c55e] inline-block" />
                    <span>EW</span><span className="w-1.5 h-1.5 rounded-full bg-[#ef4444] inline-block" />
                  </span>
                  <span>Signal Pill (Green=Preempt, Amber=Hold)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-0.5 shrink-0">
                    <span className="px-1 bg-[#7c3aed] text-white rounded text-[7px] font-bold">CAM</span>
                    <span className="px-1 bg-[#c92a2a] text-white rounded text-[7px] font-bold">!</span>
                    <span className="px-1 bg-[#334155] text-white rounded text-[7px] font-bold">·</span>
                  </span>
                  <span>CCTV (Purple=Live, Red=Overlap, Slate=Cached)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3.5 h-3.5 rounded-full bg-[#0284c7]/25 border border-[#0284c7] inline-flex items-center justify-center shrink-0">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#0284c7] border border-white text-white text-[6px] inline-flex items-center justify-center font-bold leading-none">★</span>
                  </span>
                  <span>Selected Target Incident &amp; Penalty Halo</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#c92a2a] border border-white shrink-0 ml-0.5" />
                  <span>Active Unselected Incident Pin</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b]/25 border border-[#f59e0b] shrink-0 ml-0.5" />
                  <span>LSTM Corridor Delay Zone (Amber/Red Heat)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3.5 border-t-2 border-dashed border-[#64748b] shrink-0" />
                  <span>OSM Arterial Corridors (10 Routes)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-0.5 shrink-0">
                    <span className="px-1 bg-[#15803d] text-white rounded text-[7px] font-bold">AMB</span>
                    <span className="px-1 bg-[#0284c7] text-white rounded text-[7px] font-bold">➔</span>
                  </span>
                  <span>Green=Patrol · Blue+Line=Dijkstra Route</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3.5 border-t-2 border-dashed border-[#15803d] shrink-0" />
                  <span>{hasRealDiversion ? '35× Avoid-Crash OSM Diversion' : 'OSM Diversion (pending trigger)'}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="px-1 bg-[#14171a] text-[#ef4444] rounded text-[7.5px] font-bold shrink-0">H</span>
                  <span>Trauma Hospitals (AIIMS, RML)</span>
                </div>
              </div>
            </div>
          )}
        </div>

        <MapContainer
          center={defaultCenter}
          zoom={13}
          preferCanvas={true}
          style={{ width: '100%', height: '100%', background: '#e9e7dc' }}
          zoomControl={false}
        >
          <TileLayer
            url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
            attribution='&copy; <a href="https://www.esri.com/">Esri</a> &copy; OpenStreetMap'
            maxZoom={16}
          />

          {/* Corridor Speed & LSTM Congestion Overlay (Click for God's Eye LSTM Breakdown) */}
          {layers.traffic && corridorDelays.map((c) => (
            <CircleMarker
              key={`corr-${c.corridor}`}
              center={[c.lat, c.lng]}
              radius={c.severity === 'high' ? 32 : c.severity === 'medium' ? 24 : 18}
              pathOptions={{
                color: c.severity === 'high' ? '#ef4444' : '#f59e0b',
                fillColor: c.severity === 'high' ? '#ef4444' : '#f59e0b',
                fillOpacity: c.severity === 'high' ? 0.14 : 0.08,
                weight: 0.8
              }}
              eventHandlers={{
                click: () => onInspectNode && onInspectNode({ type: 'corridor', data: c })
              }}
            >
              <Popup>
                <div className="font-mono text-xs">
                  <strong>{c.corridor}</strong><br />
                  Current: {c.current_kmh} km/h<br />
                  LSTM 15m Forecast: {c.lstm_15m_kmh} km/h<br />
                  Est. Delay: +{c.delay_minutes} min
                  <button
                    onClick={() => onInspectNode && onInspectNode({ type: 'corridor', data: c })}
                    className="mt-1.5 w-full py-1 bg-[#14171a] text-white text-[10px] font-bold rounded"
                  >
                    OPEN GOD&apos;S EYE LSTM MATH ➔
                  </button>
                </div>
              </Popup>
            </CircleMarker>
          ))}

          {/* Moving Civilian Cars (Reacting to Signals, Crash Congestion & Diversions) */}
          {layers.cars && (
            <TrafficVehiclesLayer
              vehicles={vehicles}
              showRoadSpines={true}
              corridorRoadPaths={effectiveCorridors}
            />
          )}

          {/* Multi-Intersection Controlled Traffic Signals */}
          {layers.signals && (
            <TrafficSignalsLayer
              signals={effectiveSignals}
              onSignalOverride={onSignalOverride}
              onInspectSignal={(sig) => onInspectNode && onInspectNode({ type: 'signal', data: sig })}
            />
          )}

          {/* Multi-Camera Central Delhi CCTV Network (slightly NW of intersection center to avoid overlapping signal pins) */}
          {layers.cameras && cameras.map((cam) => (
            <Marker
              key={cam.camera_id}
              position={[cam.lat + 0.0011, cam.lng - 0.0014]}
              icon={createCameraIcon(cam)}
              eventHandlers={{
                click: () => onSelectCamera && onSelectCamera(cam.camera_id)
              }}
            >
              <Popup>
                <div className="font-mono text-xs">
                  <strong className="text-[#7c3aed]">{cam.camera_id}</strong> ({cam.road})<br />
                  Clip: {cam.video_file}<br />
                  Vehicles: <strong>{cam.vehicles_detected}</strong> · Anomaly: <strong>{cam.anomaly_score}</strong>
                  <button
                    onClick={() => onInspectNode && onInspectNode({ type: 'camera', data: cam })}
                    className="mt-1.5 w-full py-1 bg-[#7c3aed] text-white text-[10px] font-bold rounded"
                  >
                    OPEN GOD&apos;S EYE CAMERA VIEW ➔
                  </button>
                </div>
              </Popup>
            </Marker>
          ))}

          {/* Hospitals */}
          <Marker position={[28.5672, 77.2100]} icon={createHospitalIcon('AIIMS')} />
          <Marker position={[28.6258, 77.2020]} icon={createHospitalIcon('RML')} />

          {/* Dynamic Incidents */}
          {layers.incidents && incidents.map((inc) => {
            const isSelected = inc.id === selectedIncidentId;
            return (
              <React.Fragment key={inc.id}>
                <Marker
                  position={[inc.lat, inc.lng]}
                  icon={createIncidentIcon(inc.severity >= 3, isSelected)}
                  eventHandlers={{
                    click: () => onSelectIncident && onSelectIncident(inc.id)
                  }}
                >
                  <Popup>
                    <div className="font-mono text-xs max-w-[230px]">
                      <div className="flex items-center justify-between mb-0.5">
                        <strong className="text-[#c92a2a] uppercase">{inc.type}: {inc.id}</strong>
                        {isSelected && <span className="bg-[#0284c7] text-white text-[9px] px-1.5 py-0.2 rounded font-bold">TARGET</span>}
                      </div>
                      <span className="text-[10px] text-[#5c6370]">Severity: <strong>{inc.severity_label || inc.severity}</strong></span><br />
                      {inc.road && <div className="font-bold text-[#14171a] mt-0.5">{inc.road}</div>}
                      <div className="text-[11px] text-[#333] mt-1">{inc.description}</div>
                      {inc.ml_metadata && (
                        <div className="mt-1.5 p-1.5 bg-[#f4f3ee] border border-[#d6d3c7] rounded text-[10px] space-y-0.5">
                          <div>RF Score: <strong>{inc.ml_metadata.rf_confidence}%</strong></div>
                          <div>XGBoost: <strong>{inc.ml_metadata.xgb_severity}</strong></div>
                          <div>LSTM 15m: <strong>{inc.ml_metadata.predicted_speed_15m} km/h</strong></div>
                        </div>
                      )}
                      <button
                        onClick={() => onSelectIncident && onSelectIncident(inc.id)}
                        className={`mt-2 w-full py-1 text-[10px] font-bold rounded transition-all ${
                          isSelected ? 'bg-[#0284c7] text-white' : 'bg-[#14171a] text-white hover:bg-[#333]'
                        }`}
                      >
                        {isSelected ? '✓ SELECTED FOR DISPATCH' : 'SELECT FOR DISPATCH'}
                      </button>
                      <button
                        onClick={() => onInspectNode && onInspectNode({ type: 'incident', data: inc })}
                        className="mt-1 w-full py-1 text-[10px] font-bold rounded bg-[#c92a2a] hover:bg-[#b02525] text-white"
                      >
                        GOD&apos;S EYE CALCULATION VIEW ➔
                      </button>
                    </div>
                  </Popup>
                </Marker>
                {isSelected && (
                  <CircleMarker
                    center={[inc.lat, inc.lng]}
                    radius={40}
                    pathOptions={{ color: '#0284c7', fillColor: '#0284c7', fillOpacity: 0.22, weight: 2 }}
                  />
                )}
              </React.Fragment>
            );
          })}

          {/* Dynamic Ambulance Fleet */}
          {layers.fleet && ambulances.map((amb) => (
            <Marker
              key={amb.id}
              position={[amb.lat, amb.lng]}
              icon={createAmbulanceIcon(amb.id, amb.eta, amb.status === 'Dispatched')}
              eventHandlers={{
                click: () => onInspectNode && onInspectNode({ type: 'ambulance', data: amb })
              }}
            >
              <Popup>
                <div className="font-mono text-xs">
                  <strong className="text-[#0284c7]">{amb.id}</strong> ({amb.status})<br />
                  Road: {amb.currentRoad || 'En Route'}<br />
                  ETA: <strong>{amb.eta}</strong>
                  <button
                    onClick={() => onInspectNode && onInspectNode({ type: 'ambulance', data: amb })}
                    className="mt-1.5 w-full py-1 bg-[#0284c7] text-white text-[10px] font-bold rounded"
                  >
                    OPEN GOD&apos;S EYE DIJKSTRA MATH ➔
                  </button>
                </div>
              </Popup>
            </Marker>
          ))}

          {/* Dynamic Dijkstra Shortest Path Polylines for Dispatched Ambulances */}
          {layers.fleet && ambulances.filter(a => a.status === 'Dispatched' && a.route_coords && a.route_coords.length > 1).map((amb) => (
            <Polyline
              key={`route-${amb.id}`}
              positions={amb.route_coords}
              pathOptions={{
                color: '#0284c7',
                weight: 4.5,
                opacity: 0.95
              }}
            />
          ))}

          {/* Genuine Computed OSM Dijkstra Diversion Bypass */}
          {layers.diversion && hasRealDiversion && (
            <Polyline
              positions={activeDiversion.polyline}
              pathOptions={{
                color: '#15803d',
                weight: 3.5,
                dashArray: '6, 6',
                opacity: 0.92
              }}
            >
              <Popup>
                <div className="font-mono text-xs">
                  <strong className="text-[#15803d]">COMPUTED OSM BYPASS</strong><br />
                  Bypass around {activeDiversion.road}<br />
                  Distance: {activeDiversion.distance_meters}m ({activeDiversion.nodes_traversed} nodes)<br />
                  Detour ETA: {activeDiversion.eta_minutes} min
                </div>
              </Popup>
            </Polyline>
          )}
        </MapContainer>
      </div>

      {/* Bottom Subpanel: Real Corridor Forecast Graph & Affected Corridors */}
      <div className="grid grid-cols-1 lg:grid-cols-12 border-t border-[#dad7cb] bg-[#faf9f5]">
        <div className="lg:col-span-8 p-3 border-r border-[#dad7cb]">
          <div className="flex items-center justify-between mb-2">
            <div className="text-[11px] font-mono font-bold text-[#14171a] uppercase tracking-wider">
              CORRIDOR CONGESTION CURVE <span className="text-[10px] text-[#5c6370]">(derived from LSTM + sim speeds)</span>
            </div>
            <div className="flex items-center gap-3 text-[10px] font-mono">
              <span className="flex items-center gap-1 text-[#c92a2a]">
                <span className="w-2.5 h-0.5 bg-[#c92a2a]" /> Unmitigated
              </span>
              <span className="flex items-center gap-1 text-[#5c6370]">
                <span className="w-2.5 h-0.5 border-t border-dashed border-[#5c6370]" /> Baseline
              </span>
              <span className="flex items-center gap-1 text-[#15803d]">
                <span className="w-2.5 h-0.5 bg-[#15803d]" /> With diversion
              </span>
            </div>
          </div>

          <div className="h-20 w-full relative">
            <svg viewBox="0 0 500 80" className="w-full h-full overflow-visible">
              <line x1="0" y1="20" x2="500" y2="20" stroke="#e3e0d5" strokeWidth="1" />
              <line x1="0" y1="50" x2="500" y2="50" stroke="#e3e0d5" strokeWidth="1" />
              <line x1="0" y1="75" x2="500" y2="75" stroke="#ccc9bc" strokeWidth="1" />
              <text x="5" y="18" fill="#888" fontSize="8" fontFamily="monospace">High</text>
              <text x="5" y="48" fill="#888" fontSize="8" fontFamily="monospace">Med</text>
              <text x="5" y="72" fill="#888" fontSize="8" fontFamily="monospace">Low</text>

              <path d={pathBaseline} fill="none" stroke="#6b7280" strokeWidth="1.5" strokeDasharray="4 3" />
              <path d={pathCongestion} fill="none" stroke="#c92a2a" strokeWidth="2.5" />
              <path d={pathDiversion} fill="none" stroke="#15803d" strokeWidth="2" />
            </svg>

            <div className="flex justify-between text-[9px] font-mono text-[#666d7a] mt-1 px-4">
              {curveData.map((pt, i) => <span key={i}>{pt.label}</span>)}
            </div>
          </div>
        </div>

        {/* Right: Dynamic Corridor Delay List */}
        <div className="lg:col-span-4 p-3 font-mono text-xs">
          <div className="text-[10px] font-bold text-[#14171a] uppercase tracking-wider mb-1.5">
            CORRIDOR DELAYS <span className="text-[#5c6370] font-normal">(LSTM 15m Forecast)</span>
          </div>
          <div className="space-y-1 text-[11px]">
            {(corridorDelays.length > 0 ? corridorDelays.slice(0, 5) : [
              { corridor: 'Waiting for telemetry...', delay_minutes: 0, severity: 'low' }
            ]).map((item, idx) => (
              <div key={idx} className="flex items-center justify-between py-0.5 border-b border-[#eceae0] last:border-none">
                <span className="text-[#14171a] font-medium truncate">{idx + 1}. {item.corridor}</span>
                <span className={`font-bold shrink-0 ml-1 ${
                  item.severity === 'high' ? 'text-[#c92a2a]' : item.severity === 'medium' ? 'text-[#d97706]' : 'text-[#15803d]'
                }`}>
                  +{item.delay_minutes} min
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default CityOperationsMap;
