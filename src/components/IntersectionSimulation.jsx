import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, Marker, Circle, Polyline, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import { RiRadarLine, RiRouteFill, RiTrafficLightFill } from 'react-icons/ri';
import {
  MapDirectionCompass,
  TrafficVehiclesLayer,
  TrafficSignalsLayer
} from './TrafficMapLayers';
import { useTrafficVehicles } from '../hooks/useTrafficVehicles';

const makeAmbIcon = (amb) => new L.DivIcon({
  className: 'custom-sig-amb-pin',
  html: `
    <div style="display:flex; align-items:center; gap:3px; background:${amb.status === 'Dispatched' ? '#0284c7' : '#334155'}; color:#fff; padding:2px 6px; border-radius:4px; border:2px solid #fff; box-shadow:0 2px 6px rgba(0,0,0,0.4); font-family:'JetBrains Mono',monospace; font-size:10px; font-weight:bold; white-space:nowrap;">
      <span>🚑 ${amb.id}</span>
      ${amb.status === 'Dispatched' ? `<span style="background:rgba(0,0,0,0.3); padding:0 4px; border-radius:2px;">${amb.eta}</span>` : ''}
    </div>
  `,
  iconSize: [amb.status === 'Dispatched' ? 98 : 66, 22],
  iconAnchor: [33, 11]
});

const makeIncIcon = () => new L.DivIcon({
  className: 'custom-sig-inc-pin',
  html: `
    <div style="width:18px; height:18px; border-radius:50%; background:#c92a2a; border:2px solid #fff; box-shadow:0 0 0 4px rgba(201,42,42,0.3); display:flex; align-items:center; justify-content:center; color:#fff; font-size:10px; font-weight:bold;">!</div>
  `,
  iconSize: [18, 18],
  iconAnchor: [9, 9]
});

const IntersectionSimulation = ({
  intersectionState,
  trafficSignals = [],
  corridorRoadPaths = [],
  ambulances = [],
  incidents = [],
  activeDiversion = null,
  corridorDelays = [],
  speedMultiplier = 1,
  onSignalOverride,
  onDivert,
  onDispatch
}) => {
  const [logs, setLogs] = useState([]);
  const [selectedSignalId, setSelectedSignalId] = useState(null);

  const { vehicles, stats: flowStats, effectiveCorridors, effectiveSignals } = useTrafficVehicles({
    corridorRoadPaths,
    activeDiversion,
    trafficSignals,
    incidents,
    corridorDelays,
    speedMultiplier,
    enabled: true
  });

  const dispatchedUnits = ambulances.filter(a => a.status === 'Dispatched');
  const primaryDispatch = dispatchedUnits[0] || null;
  const preemptedSignals = effectiveSignals.filter(s => s.preemption_active);
  const holdSignals = effectiveSignals.filter(s => s.diversion_hold);
  const hasDiversion = Boolean(activeDiversion?.polyline && activeDiversion.polyline.length > 1);

  const activeEventMsg = preemptedSignals[0]
    ? `GREEN WAVE: ${preemptedSignals.map(s => s.id.replace('SIG-DEL-', '')).join(', ')} cleared for ${preemptedSignals[0].preemption_unit}`
    : holdSignals[0]
      ? `DIVERSION HOLD: ${holdSignals.map(s => s.id.replace('SIG-DEL-', '')).join(', ')} holding crash approach RED`
      : intersectionState?.reason || '';
  const hasCriticalSignal = Boolean(preemptedSignals.length > 0 || holdSignals.length > 0);

  useEffect(() => {
    if (!activeEventMsg) return;
    setLogs((prev) => {
      if (prev[prev.length - 1]?.msg === activeEventMsg) return prev;
      return [
        ...prev.slice(-7),
        {
          id: Date.now() + Math.random(),
          time: new Date().toLocaleTimeString(),
          msg: activeEventMsg,
          isCritical: hasCriticalSignal
        }
      ];
    });
  }, [activeEventMsg, hasCriticalSignal]);

  return (
    <div className="flex flex-col lg:flex-row gap-4 h-full">
      {/* Left: Real Delhi Network Traffic, Dijkstra Route & Signal Preemption Map */}
      <div className="arch-panel border border-[#c8c5b8] bg-[#fcfbf9] text-[#14171a] flex-1 flex flex-col overflow-hidden">
        <div className="px-4 py-2.5 bg-[#f4f3ee] border-b border-[#dad7cb] flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
          <div className="flex items-center gap-2">
            <RiRadarLine className="text-[#0284c7] animate-spin" style={{ animationDuration: '6s' }} size={16} />
            <div>
              <span className="font-bold uppercase tracking-wider">
                CORRIDOR SIGNAL PREEMPTION &amp; LIVE TRAFFIC FLOW MAP
              </span>
              <div className="text-[10px] text-[#5c6370]">
                Real Central Delhi OSM roads · Moving vehicle dots obey RED signals, crash jams &amp; OSM bypass diversions
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[10px]">
            <span className={`px-2 py-0.5 rounded font-bold text-white ${
              preemptedSignals.length > 0 ? 'bg-[#15803d]' : holdSignals.length > 0 ? 'bg-[#d97706]' : 'bg-[#0284c7]'
            }`}>
              {preemptedSignals.length > 0
                ? `${preemptedSignals.length} SIGNALS IN GREEN WAVE`
                : holdSignals.length > 0
                  ? `${holdSignals.length} SIGNALS IN DIVERSION HOLD`
                  : 'ADAPTIVE NETWORK CONTROL'}
            </span>
            {onSignalOverride && (
              <button
                onClick={() => onSignalOverride(null, null)}
                className="px-2 py-0.5 bg-[#14171a] hover:bg-[#333] text-white rounded font-bold"
              >
                RESET ALL AUTO AI
              </button>
            )}
          </div>
        </div>

        {/* Interactive Leaflet Signal + Traffic Map */}
        <div className="relative flex-1 min-h-[420px] w-full">
          {/* Top-Left Live Flow Legend */}
          <div className="absolute top-3 left-3 z-[1000] pointer-events-none bg-white/95 border border-[#c8c5b8] px-2.5 py-2 rounded shadow-sm font-mono text-[9.5px] space-y-1">
            <div className="font-bold text-[#14171a] border-b border-gray-200 pb-0.5">
              LIVE TRAFFIC ({flowStats.total} CARS)
            </div>
            <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#0284c7]" /> Free-Flow ({flowStats.freeFlow})</div>
            <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b]" /> Stopped @ Red Signal ({flowStats.signalRed})</div>
            <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#dc2626]" /> Slowed Near Crash ({flowStats.congested})</div>
            <div className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#16a34a]" /> Rerouted on OSM Bypass ({flowStats.diverted})</div>
          </div>

          <MapContainer
            center={[28.6139, 77.2180]}
            zoom={13}
            preferCanvas={true}
            style={{ width: '100%', height: '100%', background: '#e9e7dc' }}
          >
            <TileLayer
              url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
              attribution='&copy; Esri &copy; OpenStreetMap'
              maxZoom={16}
            />

            {/* Road Spines + Animated Vehicles */}
            <TrafficVehiclesLayer
              vehicles={vehicles}
              showRoadSpines={true}
              corridorRoadPaths={effectiveCorridors}
            />

            {/* Incident 550m Penalty Radius + Markers */}
            {incidents.map((inc) => (
              <React.Fragment key={`sig-inc-${inc.id}`}>
                <Circle
                  center={[inc.lat, inc.lng]}
                  radius={550}
                  pathOptions={{ color: '#dc2626', fillColor: '#dc2626', fillOpacity: 0.12, weight: 1.5, dashArray: '4,4' }}
                />
                <Marker position={[inc.lat, inc.lng]} icon={makeIncIcon()}>
                  <Popup>
                    <div className="font-mono text-xs space-y-1">
                      <strong className="text-[#c92a2a]">{inc.id} ({inc.severity_label})</strong>
                      <div>{inc.road}</div>
                      <div className="text-[10px] text-[#5c6370]">Dijkstra penalizes edges inside 550m radius.</div>
                    </div>
                  </Popup>
                </Marker>
              </React.Fragment>
            ))}

            {/* Genuine OSM Diversion Bypass Corridor */}
            {hasDiversion && (
              <Polyline
                positions={activeDiversion.polyline}
                pathOptions={{ color: '#16a34a', weight: 4.5, dashArray: '7, 6', opacity: 0.92 }}
              />
            )}

            {/* Dispatched Ambulance Shortest-Path Polylines + Green-Wave Halos */}
            {dispatchedUnits.map((amb) => (
              amb.route_coords && amb.route_coords.length > 1 && (
                <Polyline
                  key={`sig-route-${amb.id}`}
                  positions={amb.route_coords}
                  pathOptions={{ color: '#0284c7', weight: 5, opacity: 0.9 }}
                />
              )
            ))}

            {preemptedSignals.map((sig) => (
              <Circle
                key={`halo-${sig.id}`}
                center={[sig.lat, sig.lng]}
                radius={320}
                pathOptions={{ color: '#16a34a', fillColor: '#22c55e', fillOpacity: 0.16, weight: 2 }}
              />
            ))}

            {/* Ambulances */}
            {ambulances.map((amb) => (
              <Marker key={`sig-amb-${amb.id}`} position={[amb.lat, amb.lng]} icon={makeAmbIcon(amb)}>
                <Popup>
                  <div className="font-mono text-xs">
                    <strong>{amb.id}</strong> — {amb.status}<br />
                    ETA: {amb.eta} · {amb.distance_meters ?? '—'}m ({amb.nodes_traversed ?? '—'} OSM nodes)
                  </div>
                </Popup>
              </Marker>
            ))}

            {/* Controlled Traffic Signals */}
            <TrafficSignalsLayer
              signals={effectiveSignals}
              onSignalOverride={onSignalOverride}
              onInspectSignal={(sig) => setSelectedSignalId(sig.id)}
            />
          </MapContainer>

          {/* 4-Way Direction Compass + Signal Arms Key (bottom-left) */}
          <MapDirectionCompass />
        </div>

        {/* Bottom Explainer Bar: How Algorithms & Signals Work Together */}
        <div className="px-4 py-2.5 bg-[#14171a] text-gray-200 border-t border-gray-800 grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px] font-mono">
          <div className="flex items-start gap-2">
            <RiRouteFill className="text-sky-400 shrink-0 mt-0.5" size={15} />
            <div>
              <div className="text-sky-300 font-bold">DIJKSTRA FASTEST ROUTE &amp; BYPASS STATUS:</div>
              {primaryDispatch ? (
                <span>
                  {primaryDispatch.id} on {primaryDispatch.nodes_traversed ?? 'OSM'} nodes ({primaryDispatch.distance_meters ?? '—'}m, ETA {primaryDispatch.eta}).{' '}
                  Preempted {preemptedSignals.length} ahead signal(s).
                </span>
              ) : (
                <span>
                  Dispatch an ambulance or click Trigger Crash Demo to watch Dijkstra clear a Green Wave across intersections.
                </span>
              )}
            </div>
          </div>

          <div className="flex items-start gap-2">
            <RiTrafficLightFill className="text-emerald-400 shrink-0 mt-0.5" size={15} />
            <div className="flex-1 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-emerald-300 font-bold">CIVILIAN TRAFFIC DIVERSION:</div>
                <span>
                  {hasDiversion
                    ? `${flowStats.diverted} vehicles rerouted via ${activeDiversion.distance_meters}m OSM bypass (${activeDiversion.penalized_edges} blocked crash edges avoided).`
                    : 'No diversion plotted yet — click Divert Traffic to split flow around incident.'}
                </span>
              </div>
              {!hasDiversion && incidents[0] && onDivert && (
                <button
                  onClick={() => onDivert(incidents[0].id)}
                  className="px-2 py-1 bg-[#15803d] hover:bg-[#166534] text-white rounded text-[10px] font-bold shrink-0"
                >
                  DIVERT NOW
                </button>
              )}
              {!primaryDispatch && incidents[0] && onDispatch && (
                <button
                  onClick={() => onDispatch(incidents[0].ml_metadata?.recommended_unit || 'AMB-01', incidents[0])}
                  className="px-2 py-1 bg-[#0284c7] hover:bg-[#0369a1] text-white rounded text-[10px] font-bold shrink-0"
                >
                  DISPATCH BEST UNIT
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Right: All 6 Intersection Controllers + Preemption Log */}
      <div className="w-full lg:w-[410px] arch-panel border border-[#c8c5b8] bg-[#fcfbf9] p-3 flex flex-col gap-2.5 font-mono text-xs overflow-hidden">
        <div className="flex items-center justify-between border-b border-[#dad7cb] pb-2">
          <div className="font-bold text-[#14171a] uppercase">
            6 DELHI INTERSECTION CONTROLLERS
          </div>
          <span className="text-[10px] text-[#5c6370]">Live 2.5s Sync</span>
        </div>

        <div className="space-y-2 overflow-y-auto pr-0.5 max-h-[380px]">
          {effectiveSignals.map((sig) => {
            const isFocused = selectedSignalId === sig.id;
            return (
              <div
                key={sig.id}
                onClick={() => setSelectedSignalId(sig.id)}
                className={`p-2 rounded border transition-all cursor-pointer ${
                  sig.preemption_active
                    ? 'bg-emerald-50 border-emerald-500'
                    : sig.diversion_hold
                      ? 'bg-amber-50 border-amber-400'
                      : isFocused
                        ? 'bg-blue-50 border-[#0284c7]'
                        : 'bg-[#f7f6f2] border-[#d6d3c7] hover:border-[#14171a]'
                }`}
              >
                <div className="flex items-center justify-between gap-1 mb-1">
                  <span className="font-bold text-[11px] text-[#14171a] truncate">
                    {sig.id.replace('SIG-DEL-', '')} · {sig.name}
                  </span>
                  <span className={`text-[8.5px] px-1.5 py-0.5 rounded font-bold text-white shrink-0 ${
                    sig.preemption_active ? 'bg-[#15803d]' : sig.diversion_hold ? 'bg-[#d97706]' : 'bg-[#475569]'
                  }`}>
                    {sig.preemption_active
                      ? `GREEN WAVE (${sig.preemption_unit})`
                      : sig.diversion_hold
                        ? 'DIVERT HOLD'
                        : 'ADAPTIVE'}
                  </span>
                </div>

                <div className="flex items-center justify-between text-[10px] mb-1">
                  <div className="flex items-center gap-2">
                    <span className="flex items-center gap-1">
                      <span className={`w-2 h-2 rounded-full ${sig.ns_light === 'GREEN' ? 'bg-emerald-500' : 'bg-red-500'}`} />
                      N/S: <strong>{sig.ns_light}</strong> ({sig.ns_queue})
                    </span>
                    <span className="flex items-center gap-1">
                      <span className={`w-2 h-2 rounded-full ${sig.ew_light === 'GREEN' ? 'bg-emerald-500' : 'bg-red-500'}`} />
                      E/W: <strong>{sig.ew_light}</strong> ({sig.ew_queue})
                    </span>
                  </div>
                  <span className="text-[#0284c7] font-bold">{sig.lstm_speed_kmh} km/h</span>
                </div>

                <div className="text-[9.5px] font-sans text-[#4a505c] leading-snug mb-1.5">
                  {sig.reason}
                </div>

                {onSignalOverride && (
                  <div className="grid grid-cols-3 gap-1 text-[9px]" onClick={(e) => e.stopPropagation()}>
                    <button
                      onClick={() => onSignalOverride('NS', sig.id)}
                      className={`py-0.5 rounded font-bold border ${
                        sig.override === 'NS' ? 'bg-[#15803d] text-white border-[#15803d]' : 'bg-white hover:bg-emerald-50 text-[#14171a] border-[#c8c5b8]'
                      }`}
                    >
                      Force N/S
                    </button>
                    <button
                      onClick={() => onSignalOverride('EW', sig.id)}
                      className={`py-0.5 rounded font-bold border ${
                        sig.override === 'EW' ? 'bg-[#0284c7] text-white border-[#0284c7]' : 'bg-white hover:bg-sky-50 text-[#14171a] border-[#c8c5b8]'
                      }`}
                    >
                      Force E/W
                    </button>
                    <button
                      onClick={() => onSignalOverride(null, sig.id)}
                      className={`py-0.5 rounded font-bold border ${
                        !sig.override ? 'bg-[#14171a] text-white border-[#14171a]' : 'bg-white hover:bg-gray-100 text-[#14171a] border-[#c8c5b8]'
                      }`}
                    >
                      Auto AI
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Queue Formula Reference */}
        <div className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded text-[9.5px] space-y-0.5">
          <div className="font-bold text-[#14171a]">Backend Signal Math:</div>
          <div>1) Ambulance within 650m of Dijkstra path -&gt; Force ambulance axis <strong>GREEN</strong></div>
          <div>2) Active crash + bypass within 550m -&gt; Hold crash axis <strong>RED</strong> (divert flow)</div>
          <div>3) Normal -&gt; <code>{intersectionState?.formula_breakdown?.ns_formula || 'max(NS_q, EW_q) gets GREEN'}</code></div>
        </div>

        <div className="flex-1 min-h-[100px] bg-[#14171a] text-gray-200 p-2.5 rounded overflow-y-auto space-y-1 text-[10px]">
          <div className="text-cyan-400 font-bold uppercase border-b border-gray-800 pb-1">Signal Preemption Log</div>
          {logs.length === 0 ? (
            <div className="text-gray-500">Listening to /ws/telemetry intersection updates...</div>
          ) : (
            logs.map(l => (
              <div key={l.id} className={l.isCritical ? 'text-emerald-300 font-bold' : 'text-gray-300'}>
                <span className="text-gray-500">[{l.time}]</span> {l.msg}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export default IntersectionSimulation;
