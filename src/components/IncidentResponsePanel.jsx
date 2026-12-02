import React, { useState } from 'react';
import {
  RiLightbulbFill,
  RiRouteLine,
  RiArrowRightLine,
  RiCheckDoubleFill,
  RiVideoFill
} from 'react-icons/ri';
import { TbAmbulance } from 'react-icons/tb';
import { API_BASE } from '../services/apiService';

const IncidentResponsePanel = ({
  selectedIncident,
  selectedCamera = null,
  incidents = [],
  ambulances = [],
  demoState = null,
  onSelectIncident,
  onClearSelectedCamera,
  onDispatch,
  onDivert,
  onNotifyHospitals,
  onOpenAudit,
  onOpenYoloInspector,
  onInspectIncident,
  onInspectCamera,
  cctvAnalysis = null
}) => {
  const [selectedAmbulanceId, setSelectedAmbulanceId] = useState('AMB-01');
  const [localNotifiedIds, setLocalNotifiedIds] = useState({});

  const currentIncident = selectedIncident || incidents[0] || {
    id: 'INC-WAITING',
    road: 'Central Delhi Monitoring Zone',
    severity_label: 'Standby',
    severity: 2,
    lat: 28.6129,
    lng: 77.2295,
    ml_metadata: {
      rf_confidence: 0,
      xgb_severity: 'Moderate',
      predicted_speed_15m: 35.0,
      nlp_emergency_flag: false
    }
  };

  const selectedAmbulance = ambulances.find(a => a.id === selectedAmbulanceId) || ambulances[0] || {
    id: 'AMB-01',
    status: 'Patrolling',
    eta: '5.0 min',
    currentRoad: 'Connaught Outer Circle'
  };

  const hospitalNotified = Boolean(currentIncident.hospital_notified || localNotifiedIds[currentIncident.id]);

  const calcDist = (amb) => {
    if (!amb || !currentIncident) return '3.2 km';
    const dLat = (amb.lat - currentIncident.lat) * 111;
    const dLng = (amb.lng - currentIncident.lng) * 97;
    const dist = Math.sqrt(dLat * dLat + dLng * dLng);
    return `${dist.toFixed(1)} km`;
  };

  const handleDispatchClick = () => {
    if (onDispatch) {
      onDispatch(selectedAmbulanceId, currentIncident);
    }
  };

  const handleHospitalClick = () => {
    setLocalNotifiedIds(prev => ({ ...prev, [currentIncident.id]: true }));
    if (onNotifyHospitals) {
      onNotifyHospitals('AIIMS Trauma Centre', currentIncident);
    }
  };

  const activeCam = selectedCamera || cctvAnalysis;
  const frameStamp = activeCam?.frame_num ?? activeCam?.timestamp ?? 'init';
  const camFrameUrl = selectedCamera
    ? `${API_BASE}/api/cctv/frame?camera_id=${encodeURIComponent(selectedCamera.camera_id)}&t=${encodeURIComponent(frameStamp)}`
    : `${API_BASE}/api/cctv/frame?t=${encodeURIComponent(frameStamp)}`;

  return (
    <div className="arch-panel rounded-none border border-[#c8c5b8] flex flex-col h-full bg-[#fcfbf9] overflow-hidden">
      {/* Panel Top Header */}
      <div className="p-3 border-b border-[#dad7cb] flex items-center justify-between bg-[#f4f3ee]">
        <div className="flex items-center gap-2">
          <span className="arch-header-badge">03</span>
          <div>
            <h2 className="text-xs font-bold font-mono uppercase tracking-wider text-[#14171a]">
              INCIDENT RESPONSE & DISPATCH
            </h2>
            <p className="text-[10px] font-mono text-[#5c6370]">
              DYNAMIC DIJKSTRA ROUTING
            </p>
          </div>
        </div>

        <span className={`text-white text-[10px] font-mono font-bold px-2 py-0.5 rounded tracking-widest uppercase ${
          currentIncident.severity >= 3 ? 'bg-[#c92a2a]' : 'bg-[#d97706]'
        }`}>
          {currentIncident.severity_label || 'MONITOR'}
        </span>
      </div>

      <div className="p-3 flex-1 overflow-y-auto space-y-3 font-mono text-xs">
        {incidents.length > 0 && (
          <div className="bg-[#f0eee6] p-2 rounded border border-[#dad7cb]">
            <div className="flex items-center justify-between text-[10px] text-[#5c6370] font-bold mb-1">
              <span>SELECT ACTIVE INCIDENT:</span>
              <span className="text-[#c92a2a]">{incidents.length} DETECTED</span>
            </div>
            <select
              value={currentIncident.id}
              onChange={(e) => onSelectIncident && onSelectIncident(e.target.value)}
              className="w-full bg-white border border-[#c8c5b8] rounded px-2 py-1 text-[11px] font-mono font-semibold text-[#14171a] focus:outline-none focus:border-[#14171a]"
            >
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  [{inc.severity_label}] {inc.id} - {inc.road} ({inc.source || inc.type})
                </option>
              ))}
            </select>
          </div>
        )}

        {/* CCTV Camera Thumbnail & Full Inspector Link */}
        <div className="border-b border-[#eceae0] pb-3 space-y-2">
          {selectedCamera && (
            <div className="flex items-center justify-between bg-[#f5f3ff] border border-[#ddd6fe] rounded px-2 py-1 text-[10px]">
              <span className="font-bold text-[#6d28d9]">
                📹 {selectedCamera.camera_id} SELECTED
              </span>
              {onClearSelectedCamera && (
                <button
                  onClick={onClearSelectedCamera}
                  className="text-[#5c6370] hover:text-[#14171a] font-bold"
                  title="Return to incident view"
                >
                  ✕ CLEAR
                </button>
              )}
            </div>
          )}

          <div className="flex gap-3 items-start">
            <div className="relative w-28 h-20 bg-[#14171a] rounded overflow-hidden border border-[#555a66] shrink-0">
              <img
                src={camFrameUrl}
                alt="Live YOLO CCTV Analysis"
                className="w-full h-full object-cover"
                onError={(e) => { e.target.src = '/cctv_live_frame.jpg'; }}
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-black/30 pointer-events-none" />

              <div className="absolute top-1 left-1 bg-black/75 text-[8px] text-emerald-400 px-1 py-0.2 rounded flex items-center gap-1">
                <span className="w-1 h-1 rounded-full bg-emerald-400 animate-ping" />
                <span>#{activeCam?.frame_num ?? 0}</span>
              </div>
              <div className={`absolute bottom-1 right-1 text-[8px] px-1 py-0.2 rounded font-bold text-white ${
                activeCam?.collision_flag ? 'bg-red-600/90' : 'bg-emerald-700/80'
              }`}>
                {activeCam?.collision_flag ? 'OVERLAP' : 'YOLOv8'}
              </div>
            </div>

            <div className="min-w-0 flex-1">
              <h3 className="text-sm font-bold text-[#14171a] leading-tight truncate" style={{ fontFamily: "'Oswald', sans-serif" }}>
                {selectedCamera ? selectedCamera.road : currentIncident.road}
              </h3>
              <div className="text-[10px] text-[#5c6370] font-mono mt-0.5 truncate">
                {selectedCamera
                  ? <>CLIP: <strong className="text-[#14171a]">{selectedCamera.video_file}</strong></>
                  : <>ID: <strong className="text-[#14171a]">{currentIncident.id}</strong> · {currentIncident.timestamp || 'Live'}</>}
              </div>

              <div className="mt-1.5 space-y-0.5 text-[11px] text-[#333740] font-sans">
                <div className="flex items-center gap-1.5">
                  <span className="text-[#c92a2a]">📍</span>
                  <span>{selectedCamera ? `${selectedCamera.lat}, ${selectedCamera.lng}` : `${currentIncident.lat}, ${currentIncident.lng}`}</span>
                </div>
                {selectedCamera ? (
                  <div className="flex items-center gap-1.5">
                    <span className="text-[#7c3aed]">📹</span>
                    <span>Vehicles: <strong>{selectedCamera.vehicles_detected ?? 0}</strong> · Anomaly: <strong>{selectedCamera.anomaly_score ?? 0.15}</strong></span>
                  </div>
                ) : (
                  <div className="flex items-center gap-1.5">
                    <span className="text-[#0284c7]">⚡</span>
                    <span>RF: <strong>{currentIncident.ml_metadata?.rf_confidence ?? 0}%</strong> · XGB: <strong>{currentIncident.ml_metadata?.xgb_severity || currentIncident.severity_label}</strong></span>
                  </div>
                )}
                {!selectedCamera && currentIncident.ml_metadata?.recommended_unit && (
                  <div className="text-[10px] font-mono text-[#15803d] font-bold">
                    AI Best Unit: {currentIncident.ml_metadata.recommended_unit} ({currentIncident.ml_metadata.recommended_eta_min}m)
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5">
            <button
              onClick={() => {
                if (selectedCamera && onInspectCamera) onInspectCamera(selectedCamera);
                else if (onInspectIncident) onInspectIncident(currentIncident);
              }}
              className="py-1 px-2 bg-[#14171a] hover:bg-[#333842] text-white text-[10px] font-mono font-bold rounded flex items-center justify-center gap-1 transition-all"
            >
              <span>GOD&apos;S EYE MATH ➔</span>
            </button>
            <button
              onClick={() => onOpenYoloInspector && onOpenYoloInspector()}
              className="py-1 px-2 bg-[#f0eee6] hover:bg-[#e5e2d6] border border-[#c8c5b8] text-[#14171a] text-[10px] font-mono font-bold rounded flex items-center justify-center gap-1 transition-all"
            >
              <RiVideoFill className="text-[#c92a2a]" size={12} />
              <span>YOLO INSPECTOR</span>
            </button>
          </div>
        </div>

        {/* Automation vs Operator Action Banner + One-Click Full Execution */}
        <div className="p-2 rounded border border-[#bae6fd] bg-[#f0f9ff] space-y-1.5">
          <div className="flex items-center justify-between text-[10px]">
            <span className="font-bold text-[#0369a1]">
              {demoState?.auto_dispatch_enabled ? 'AUTONOMOUS DISPATCH: ON' : 'OPERATOR APPROVAL MODE'}
            </span>
            <span className="text-[9px] text-[#5c6370]">
              {currentIncident.status || 'Needs Review'}
            </span>
          </div>
          <button
            onClick={() => {
              const bestUnit = currentIncident.ml_metadata?.recommended_unit || selectedAmbulanceId;
              if (onDispatch) onDispatch(bestUnit, currentIncident);
              if (onDivert) onDivert(currentIncident.id);
              handleHospitalClick();
            }}
            className="w-full py-1.5 px-2 rounded bg-[#15803d] hover:bg-[#166534] text-white font-bold text-[10px] tracking-wide transition-all"
          >
            AUTO-EXECUTE RESPONSE ({currentIncident.ml_metadata?.recommended_unit || selectedAmbulanceId} + DIVERT + HOSPITAL)
          </button>
        </div>

        {/* Step 1: Interactive Ambulance Selector */}
        <div className="bg-[#f7f6f2] p-2.5 rounded border border-[#d6d3c7] space-y-2">
          <div className="flex items-center justify-between text-[11px] font-bold text-[#14171a]">
            <span className="flex items-center gap-1.5">
              <TbAmbulance className="text-[#0284c7]" size={16} />
              <span>SELECT EMERGENCY AMBULANCE:</span>
            </span>
            <span className="text-[10px] text-[#5c6370]">{ambulances.length} UNITS</span>
          </div>

          <div className="grid grid-cols-1 gap-1.5">
            {ambulances.map((amb) => {
              const isSelected = amb.id === selectedAmbulanceId;
              const dist = calcDist(amb);
              return (
                <div
                  key={amb.id}
                  onClick={() => setSelectedAmbulanceId(amb.id)}
                  className={`p-2 rounded border cursor-pointer transition-all flex items-center justify-between text-[11px] ${
                    isSelected
                      ? 'bg-[#eff6ff] border-[#0284c7] font-bold text-[#1e3a8a]'
                      : 'bg-white border-[#dad7cb] text-[#333] hover:bg-[#faf9f5]'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={`w-2 h-2 rounded-full shrink-0 ${
                      amb.status === 'Dispatched' ? 'bg-[#ef4444] animate-ping' : 'bg-[#15803d]'
                    }`} />
                    <span>{amb.id}</span>
                    <span className="text-[10px] text-[#5c6370] truncate">({amb.currentRoad || amb.status})</span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-[10px] text-[#0284c7] font-mono">{dist}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded font-mono ${
                      amb.status === 'Dispatched' ? 'bg-red-100 text-red-800' : 'bg-green-100 text-green-800'
                    }`}>
                      {amb.status}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          <button
            onClick={handleDispatchClick}
            className="w-full mt-2 py-2.5 rounded bg-[#0284c7] hover:bg-[#0369a1] text-white font-mono font-bold text-xs uppercase tracking-wider flex items-center justify-center gap-2 shadow-md transition-all active:scale-[0.98]"
          >
            <TbAmbulance size={18} />
            <span>DISPATCH {selectedAmbulanceId} VIA DIJKSTRA ROUTE</span>
            <RiArrowRightLine size={16} />
          </button>
        </div>

        {/* Action Steps: Computed Diversion & Hospital Alert */}
        <div className="space-y-1.5 pt-1">
          <div
            onClick={() => onDivert && onDivert(currentIncident.id)}
            className="p-2 rounded border cursor-pointer transition-all flex items-center justify-between bg-[#f0fdf4] border-[#86efac] text-[#14532d] hover:bg-[#dcfce7]"
          >
            <div className="flex items-center gap-2.5">
              <div className="p-1.5 rounded bg-[#15803d] text-white">
                <RiRouteLine size={16} />
              </div>
              <div>
                <div className="font-bold text-[11px] leading-tight">
                  COMPUTE & PLOT TRAFFIC DIVERSION
                </div>
                <div className="text-[10px] text-[#5c6370] font-sans">
                  Run OSM Dijkstra bypass avoiding {currentIncident.road}
                </div>
              </div>
            </div>
            <RiArrowRightLine className="text-[#15803d]" />
          </div>

          <div
            onClick={handleHospitalClick}
            className={`p-2 rounded border cursor-pointer transition-all flex items-center justify-between ${
              hospitalNotified
                ? 'bg-[#ecfdf5] border-[#10b981] text-[#065f46]'
                : 'bg-[#fef2f2] border-[#fca5a5] text-[#7f1d1d] hover:bg-[#fee2e2]'
            }`}
          >
            <div className="flex items-center gap-2.5">
              <div className={`p-1.5 rounded text-white font-bold text-xs flex items-center justify-center w-6 h-6 ${
                hospitalNotified ? 'bg-[#10b981]' : 'bg-[#c92a2a]'
              }`}>
                {hospitalNotified ? <RiCheckDoubleFill size={14} /> : 'H'}
              </div>
              <div>
                <div className="font-bold text-[11px] leading-tight flex items-center gap-1.5">
                  <span>AIIMS TRAUMA CENTRE</span>
                  {hospitalNotified && (
                    <span className="text-[9px] bg-emerald-200 text-emerald-900 px-1 rounded font-mono">
                      ALERT ACKNOWLEDGED
                    </span>
                  )}
                </div>
                <div className="text-[10px] text-[#5c6370] font-sans">
                  {hospitalNotified
                    ? 'Bay 3 Reserved · Recorded in backend state'
                    : 'Click to reserve bay in backend state'}
                </div>
              </div>
            </div>
            <RiArrowRightLine className={hospitalNotified ? 'text-[#10b981]' : 'text-[#c92a2a]'} />
          </div>
        </div>

        {/* AI Decision Reasoning Box */}
        <div className="bg-[#fcfbf7] border border-[#d6d3c7] rounded p-2.5">
          <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#14171a] mb-1.5">
            <RiLightbulbFill className="text-[#eab308]" size={14} />
            <span>AI DECISION REASONING</span>
          </div>

          <ul className="text-[10px] font-mono text-[#4a505c] space-y-1 pl-1">
            <li className="flex items-start gap-1.5">
              <span className="text-[#c92a2a]">•</span>
              <span>RF Severity Probability: <strong className="text-[#14171a]">{currentIncident.ml_metadata?.rf_confidence ?? 0}%</strong></span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="text-[#d97706]">•</span>
              <span>LSTM 15m Speed Forecast: <strong className="text-[#14171a]">{currentIncident.ml_metadata?.predicted_speed_15m ?? 35} km/h</strong></span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="text-[#0284c7]">•</span>
              <span>Selected Unit: <strong className="text-[#14171a]">{selectedAmbulanceId} ({calcDist(selectedAmbulance)} away)</strong></span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="text-[#15803d]">•</span>
              <span>OSM Graph penalizes incident radius + Open-Meteo rain friction</span>
            </li>
          </ul>
        </div>
      </div>

      {/* Footer Metrics */}
      <div className="p-3 border-t border-[#dad7cb] bg-[#f4f3ee] space-y-2">
        <div className="flex items-center justify-between text-xs font-mono">
          <div>
            <div className="text-[9px] uppercase text-[#666d7a]">RF CONFIDENCE</div>
            <div className="text-base font-bold text-[#14171a]">{currentIncident.ml_metadata?.rf_confidence ?? 0}%</div>
          </div>

          <div className="border-l border-[#d2cfc3] pl-3">
            <div className="text-[9px] uppercase text-[#666d7a]">UNIT STATUS</div>
            <div className="text-sm font-bold text-[#0284c7]">{selectedAmbulance.status}</div>
          </div>

          <div className="border-l border-[#d2cfc3] pl-3">
            <div className="text-[9px] uppercase text-[#666d7a]">EST. ETA</div>
            <div className="text-base font-bold text-[#15803d]">{selectedAmbulance.eta}</div>
          </div>
        </div>

        <button
          onClick={() => onOpenAudit && onOpenAudit(currentIncident, selectedAmbulance)}
          className="w-full py-1.5 px-2 bg-[#14171a] hover:bg-[#333842] text-white text-[10px] font-mono font-bold rounded flex items-center justify-center gap-1.5 transition-all shadow-sm"
        >
          <span>VIEW FORENSIC INCIDENT DOSSIER</span>
          <span>➔</span>
        </button>
      </div>
    </div>
  );
};

export default IncidentResponsePanel;
