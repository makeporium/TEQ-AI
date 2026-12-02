import React from 'react';
import { CircleMarker, Marker, Polyline, Popup, Tooltip } from 'react-leaflet';
import L from 'leaflet';

const createSignalIcon = (sig) => {
  const shortId = sig.id?.replace('SIG-DEL-', '') || 'SIG';
  const nsColor = sig.ns_light === 'GREEN' ? '#22c55e' : '#ef4444';
  const ewColor = sig.ew_light === 'GREEN' ? '#22c55e' : '#ef4444';
  const borderColor = sig.preemption_active
    ? '#22c55e'
    : sig.diversion_hold
      ? '#f59e0b'
      : '#ffffff';
  const ringShadow = sig.preemption_active
    ? '0 0 0 3px rgba(34,197,94,0.45), 0 2px 6px rgba(0,0,0,0.4)'
    : '0 2px 5px rgba(0,0,0,0.35)';

  return new L.DivIcon({
    className: 'custom-signal-pin',
    html: `
      <div style="display:flex; align-items:center; gap:4px; background:#14171a; color:#ffffff; padding:2px 6px; border-radius:4px; border:2px solid ${borderColor}; box-shadow:${ringShadow}; font-family:'JetBrains Mono',monospace; font-size:9px; font-weight:bold; white-space:nowrap;">
        <span style="color:#94a3b8; font-size:8px;">${shortId}</span>
        <span style="display:inline-flex; align-items:center; gap:2px;" title="N/S Light">
          <span style="font-size:7px; color:#cbd5e1;">NS</span>
          <span style="width:7px; height:7px; border-radius:50%; background:${nsColor}; display:inline-block;"></span>
        </span>
        <span style="display:inline-flex; align-items:center; gap:2px;" title="E/W Light">
          <span style="font-size:7px; color:#cbd5e1;">EW</span>
          <span style="width:7px; height:7px; border-radius:50%; background:${ewColor}; display:inline-block;"></span>
        </span>
        ${sig.preemption_active ? `<span style="background:#15803d; color:#fff; padding:0 3px; border-radius:2px; font-size:8px;">⚡${sig.preemption_unit || 'PREEMPT'}</span>` : ''}
        ${!sig.preemption_active && sig.diversion_hold ? `<span style="background:#d97706; color:#fff; padding:0 3px; border-radius:2px; font-size:8px;">DIVERT</span>` : ''}
      </div>
    `,
    iconSize: [sig.preemption_active ? 118 : 88, 22],
    iconAnchor: [sig.preemption_active ? 59 : 44, 11]
  });
};

export const TrafficVehiclesLayer = ({ vehicles = [], showRoadSpines = false, corridorRoadPaths = [] }) => (
  <>
    {showRoadSpines && corridorRoadPaths.map((corr) => (
      <Polyline
        key={`spine-${corr.id}`}
        positions={corr.polyline}
        pathOptions={{
          color: '#64748b',
          weight: 2,
          dashArray: '4, 6',
          opacity: 0.45
        }}
      />
    ))}

    {vehicles.map((v) => {
      if (v.lat === undefined || v.lng === undefined) return null;
      const color = v.status === 'CONGESTED'
        ? '#dc2626'
        : v.status === 'SIGNAL_RED'
          ? '#f59e0b'
          : v.status === 'DIVERTED'
            ? '#16a34a'
            : '#0284c7';
      return (
        <CircleMarker
          key={v.id}
          center={[v.lat, v.lng]}
          radius={v.status === 'DIVERTED' || v.status === 'CONGESTED' ? 5.5 : 4.5}
          pathOptions={{
            color: '#ffffff',
            weight: 1.4,
            fillColor: color,
            fillOpacity: 0.95
          }}
        >
          <Tooltip direction="top" offset={[0, -4]} opacity={0.95}>
            <div className="font-mono text-[10px]">
              <strong>{v.id}</strong> · {v.status.replace('_', ' ')} ({v.speedKmh} km/h)<br />
              {v.corridorName}
            </div>
          </Tooltip>
        </CircleMarker>
      );
    })}
  </>
);

export const TrafficSignalsLayer = ({
  signals = [],
  onSignalOverride = null,
  onInspectSignal = null
}) => (
  <>
    {signals.map((sig) => {
      const junctionColor = sig.preemption_active
        ? '#16a34a'
        : sig.diversion_hold
          ? '#d97706'
          : '#334155';
      // Offset badge slightly south-east so it never collides with the CCTV camera badge at exact [lat, lng]
      const badgePos = [sig.lat - 0.0014, sig.lng + 0.0016];
      return (
        <React.Fragment key={sig.id}>
          <CircleMarker
            center={[sig.lat, sig.lng]}
            radius={sig.preemption_active ? 10 : 8}
            pathOptions={{
              color: junctionColor,
              weight: 2.5,
              fillColor: sig.ns_light === 'GREEN' ? '#22c55e' : '#ef4444',
              fillOpacity: 0.5
            }}
          />
          <Polyline
            positions={[[sig.lat, sig.lng], badgePos]}
            pathOptions={{ color: junctionColor, weight: 1.5, dashArray: '2,3', opacity: 0.85 }}
          />
          <Marker
            position={badgePos}
            icon={createSignalIcon(sig)}
          >
            <Popup>
              <div className="font-mono text-xs min-w-[215px] space-y-1.5">
                <div className="flex items-center justify-between gap-2 border-b border-gray-200 pb-1">
                  <strong className="text-[#14171a]">{sig.name}</strong>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded font-bold text-white ${
                    sig.preemption_active ? 'bg-[#15803d]' : sig.diversion_hold ? 'bg-[#d97706]' : 'bg-[#0284c7]'
                  }`}>
                    {sig.preemption_active ? 'GREEN WAVE' : sig.diversion_hold ? 'DIVERT HOLD' : 'ADAPTIVE'}
                  </span>
                </div>
                <div className="text-[10px] space-y-0.5">
                  <div>
                    N/S Signal: <strong className={sig.ns_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{sig.ns_light}</strong>
                    {' · '}
                    E/W Signal: <strong className={sig.ew_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{sig.ew_light}</strong>
                  </div>
                  <div>Queues: <strong>NS {sig.ns_queue}</strong> vs <strong>EW {sig.ew_queue}</strong> · LSTM <strong>{sig.lstm_speed_kmh} km/h</strong></div>
                  <div className="text-[#4a505c]">{sig.reason}</div>
                </div>
                {onSignalOverride && (
                  <div className="grid grid-cols-3 gap-1 pt-1 text-[9px]">
                    <button
                      onClick={() => onSignalOverride('NS', sig.id)}
                      className="py-1 bg-[#15803d] hover:bg-[#166534] text-white rounded font-bold"
                    >
                      Force N/S
                    </button>
                    <button
                      onClick={() => onSignalOverride('EW', sig.id)}
                      className="py-1 bg-[#0284c7] hover:bg-[#0369a1] text-white rounded font-bold"
                    >
                      Force E/W
                    </button>
                    <button
                      onClick={() => onSignalOverride(null, sig.id)}
                      className="py-1 bg-[#14171a] hover:bg-[#333] text-white rounded font-bold"
                    >
                      Auto AI
                    </button>
                  </div>
                )}
                {onInspectSignal && (
                  <button
                    onClick={() => onInspectSignal(sig)}
                    className="w-full py-1 bg-[#f4f3ee] hover:bg-[#e5e2d6] border border-[#c8c5b8] text-[#14171a] rounded text-[9.5px] font-bold"
                  >
                    GOD&apos;S EYE SIGNAL MATH ➔
                  </button>
                )}
              </div>
            </Popup>
          </Marker>
        </React.Fragment>
      );
    })}
  </>
);
