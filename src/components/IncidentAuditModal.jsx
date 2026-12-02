import React from 'react';
import {
  RiCloseLine,
  RiPrinterFill,
  RiShieldCheckFill,
  RiAlertFill,
  RiVideoFill,
  RiTempHotFill,
  RiRoadMapFill,
  RiHospitalFill
} from 'react-icons/ri';
import { TbAmbulance } from 'react-icons/tb';
import { API_BASE } from '../services/apiService';

const IncidentAuditModal = ({
  isOpen,
  onClose,
  incident,
  weather,
  ambulance,
  cctvAnalysis
}) => {
  if (!isOpen || !incident) return null;

  const ml = incident.ml_metadata || {};
  const w = weather || {
    temperature_c: 20.3,
    temperature_f: 68.5,
    humidity_pct: 71,
    rain_mm: 0.0,
    visibility_miles: 4.3,
    description: 'Open-Meteo Baseline'
  };

  const amb = ambulance || {
    id: 'AMB-01',
    status: 'Patrolling',
    eta: 'N/A',
    currentRoad: 'Connaught Outer Circle',
    nodes_traversed: null,
    distance_meters: null
  };

  const videoFile = ml.camera_video_file || cctvAnalysis?.video_file || 'Unknown Stream';
  const frameNum = ml.camera_frame_num ?? cctvAnalysis?.frame_num ?? '—';
  const anomalyScore = ml.camera_anomaly_score ?? cctvAnalysis?.anomaly_score ?? '—';
  const hospitalName = incident.hospital_name || 'AIIMS Trauma Centre';
  const hospitalState = incident.hospital_notified ? 'Alert Acknowledged (Bay 3 Reserved)' : 'Not Yet Notified (Click Hospital Link in Panel)';

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="fixed inset-0 z-[3000] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="relative w-full max-w-4xl bg-[#fcfbf9] border-2 border-[#14171a] shadow-2xl rounded-none text-[#14171a] font-mono my-8 max-h-[92vh] flex flex-col overflow-hidden print:border-none print:shadow-none print:m-0 print:max-h-full">

        {/* Printable Header Banner */}
        <div className="bg-[#14171a] text-white p-4 flex items-center justify-between border-b-2 border-[#c92a2a]">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 bg-[#c92a2a] text-white flex items-center justify-center font-bold text-lg rounded">
              TEQ
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-widest text-[#9ca3af]">
                DELHI AUTONOMOUS TRAFFIC OPERATIONS & RESCUE COMMAND
              </div>
              <h1 className="text-base font-bold tracking-wider">
                FORENSIC INCIDENT INVESTIGATION REPORT
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 print:hidden">
            <button
              onClick={handlePrint}
              className="px-3 py-1.5 bg-[#0284c7] hover:bg-[#0369a1] text-white text-xs font-bold rounded flex items-center gap-1.5 transition-all shadow"
            >
              <RiPrinterFill size={14} />
              <span>PRINT / EXPORT PDF</span>
            </button>
            <button
              onClick={onClose}
              className="p-1.5 bg-[#374151] hover:bg-[#4b5563] text-white rounded transition-all"
            >
              <RiCloseLine size={18} />
            </button>
          </div>
        </div>

        {/* Modal Scrollable Body */}
        <div className="p-5 flex-1 overflow-y-auto space-y-4 text-xs bg-[#fbfaf6]">
          {/* Top Dossier Metadata Bar */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2 bg-[#f4f3ee] p-3 border border-[#d6d3c7] rounded">
            <div>
              <span className="text-[9px] uppercase text-[#666d7a] block">INCIDENT CASE ID</span>
              <strong className="text-sm text-[#c92a2a]">{incident.id}</strong>
            </div>
            <div>
              <span className="text-[9px] uppercase text-[#666d7a] block">TIMESTAMP / SOURCE</span>
              <strong>{incident.timestamp || 'Live'} · {incident.source || 'replay'}</strong>
            </div>
            <div>
              <span className="text-[9px] uppercase text-[#666d7a] block">AI SEVERITY LEVEL</span>
              <span className="inline-block px-1.5 py-0.5 bg-[#c92a2a] text-white text-[10px] font-bold rounded">
                {incident.severity_label || 'Moderate'} (SEV {incident.severity ?? 2})
              </span>
            </div>
            <div>
              <span className="text-[9px] uppercase text-[#666d7a] block">REVIEW STATUS</span>
              <span className="text-[#15803d] font-bold flex items-center gap-1">
                <RiShieldCheckFill size={14} />
                <span>{ml.manual_review_required ? 'CANDIDATE (REVIEW)' : (incident.status || 'ACTIVE')}</span>
              </span>
            </div>
          </div>

          {/* Section 1: Spatial & Temporal Coordinates */}
          <div className="border border-[#d6d3c7] p-3.5 bg-white rounded space-y-1.5">
            <div className="flex items-center gap-2 text-[#14171a] font-bold pb-1 border-b border-[#eceae0]">
              <RiRoadMapFill className="text-[#0284c7]" size={16} />
              <span className="uppercase tracking-wider">1. SPATIAL & PIPELINE ORIGIN TELEMETRY</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1 text-[11px]">
              <div>
                <span className="text-[#666d7a]">Target Road Corridor:</span><br />
                <strong>{incident.road || 'Central Delhi Corridor'}</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">GPS Coordinates:</span><br />
                <strong>Lat: {incident.lat}, Lng: {incident.lng}</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Pipeline Lineage:</span><br />
                <strong>
                  {ml.spark_joined
                    ? `Kafka (P:${ml.kafka_partition ?? 0} Off:${ml.kafka_offset ?? '—'}) -> Spark Fused (${ml.spark_vector_size || 8} feats)`
                    : (incident.source || 'Local Stream Loop')}
                </strong>
              </div>
            </div>
          </div>

          {/* Section 2: Visual CCTV Evidence & YOLOv8 Kinematics */}
          <div className="border border-[#d6d3c7] p-3.5 bg-white rounded space-y-2">
            <div className="flex items-center gap-2 text-[#14171a] font-bold pb-1 border-b border-[#eceae0]">
              <RiVideoFill className="text-[#c92a2a]" size={16} />
              <span className="uppercase tracking-wider">2. CCTV COMPUTER VISION OBSERVATION</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
              <div className="md:col-span-5 relative h-36 bg-[#14171a] rounded overflow-hidden border border-[#555] flex items-center justify-center">
                <img
                  src={`${API_BASE}/api/cctv/frame?t=${Date.now()}`}
                  alt="YOLO CCTV Frame"
                  className="w-full h-full object-cover"
                  onError={(e) => { e.target.src = '/cctv_live_frame.jpg'; }}
                />
                <div className="absolute top-1.5 left-1.5 bg-black/80 text-emerald-400 text-[9px] px-1.5 py-0.5 rounded font-mono">
                  {videoFile} (#{frameNum})
                </div>
                <div className="absolute bottom-1.5 right-1.5 bg-red-600/90 text-white text-[9px] px-1.5 py-0.5 rounded font-bold">
                  YOLOv8 HEURISTIC
                </div>
              </div>

              <div className="md:col-span-7 space-y-1.5 text-[11px]">
                <div className="flex justify-between border-b border-[#f0eee6] pb-1">
                  <span className="text-[#666d7a]">Vision Detection Model:</span>
                  <strong>YOLOv8 Nano (yolov8n.pt, COCO vehicles)</strong>
                </div>
                <div className="flex justify-between border-b border-[#f0eee6] pb-1">
                  <span className="text-[#666d7a]">Observed Anomaly Score:</span>
                  <strong className="text-[#c92a2a]">{anomalyScore} / 1.00</strong>
                </div>
                <div className="flex justify-between border-b border-[#f0eee6] pb-1">
                  <span className="text-[#666d7a]">Source Video & Frame:</span>
                  <strong>{videoFile} · Frame {frameNum}</strong>
                </div>
                <div className="flex justify-between border-b border-[#f0eee6] pb-1">
                  <span className="text-[#666d7a]">Audio Telemetry Join:</span>
                  <strong>{ml.acoustic_peak_db ? `${ml.acoustic_peak_db} dB (sim acoustic topic)` : 'Not fused on this event'}</strong>
                </div>
              </div>
            </div>
          </div>

          {/* Section 3: Machine Learning Model Decision Matrix */}
          <div className="border border-[#d6d3c7] p-3.5 bg-white rounded space-y-2">
            <div className="flex items-center gap-2 text-[#14171a] font-bold pb-1 border-b border-[#eceae0]">
              <RiAlertFill className="text-[#d97706]" size={16} />
              <span className="uppercase tracking-wider">3. MULTI-MODEL MACHINE LEARNING DECISION MATRIX</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-2 text-[10px]">
              <div className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded">
                <span className="text-[#666d7a] block">MODEL 1 (RANDOM FOREST)</span>
                <strong className="text-sm block my-0.5">Score: {ml.rf_confidence ?? 'N/A'}%</strong>
                <span>Severity ≥ 3 classifier on 200k US Accidents records.</span>
              </div>

              <div className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded">
                <span className="text-[#666d7a] block">MODEL 2 (XGBOOST SMOTE)</span>
                <strong className="text-sm text-[#c92a2a] block my-0.5">{ml.xgb_severity || incident.severity_label}</strong>
                <span>4-class severity classifier (Low/Mod/High/Crit).</span>
              </div>

              <div className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded">
                <span className="text-[#666d7a] block">MODEL 3 (PYTORCH LSTM)</span>
                <strong className="text-sm text-[#0284c7] block my-0.5">{ml.predicted_speed_15m ?? 'N/A'} km/h</strong>
                <span>15-min speed forecast on rolling corridor sequences.</span>
              </div>

              <div className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded">
                <span className="text-[#666d7a] block">MODEL 4 (TF-IDF NLP)</span>
                <strong className="text-sm text-[#15803d] block my-0.5">
                  {ml.nlp_emergency_flag ? `EMERGENCY (${ml.nlp_confidence || 0}%)` : (ml.nlp_raw_text ? 'ROUTINE TEXT' : 'N/A (VIDEO)')}
                </strong>
                <span>{ml.nlp_raw_text ? `"${ml.nlp_raw_text.slice(0, 60)}"` : 'Evaluated only on citizen text inputs.'}</span>
              </div>
            </div>
          </div>

          {/* Section 4: Atmospheric & Road Pavement Friction */}
          <div className="border border-[#d6d3c7] p-3.5 bg-white rounded space-y-1.5">
            <div className="flex items-center gap-2 text-[#14171a] font-bold pb-1 border-b border-[#eceae0]">
              <RiTempHotFill className="text-[#10b981]" size={16} />
              <span className="uppercase tracking-wider">4. METEOROLOGICAL TELEMETRY (OPEN-METEO LIVE API)</span>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-2 pt-1 text-[11px]">
              <div>
                <span className="text-[#666d7a]">Ambient Temperature:</span><br />
                <strong>{w.temperature_c}°C ({w.temperature_f}°F)</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Atmospheric Humidity:</span><br />
                <strong>{w.humidity_pct}%</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Precipitation / Rain:</span><br />
                <strong>{w.rain_mm} mm (Factor: {(1.0 + (w.rain_mm || 0) * 0.05).toFixed(2)}x)</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Visibility / Condition:</span><br />
                <strong>{w.visibility_miles} miles ({w.description})</strong>
              </div>
            </div>
          </div>

          {/* Section 5: Dispatch Action & Hospital Handoff Logistics */}
          <div className="border border-[#d6d3c7] p-3.5 bg-white rounded space-y-1.5">
            <div className="flex items-center gap-2 text-[#14171a] font-bold pb-1 border-b border-[#eceae0]">
              <TbAmbulance className="text-[#0284c7]" size={18} />
              <span className="uppercase tracking-wider">5. EMERGENCY DISPATCH & DIJKSTRA ROUTING LOGISTICS</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1 text-[11px]">
              <div>
                <span className="text-[#666d7a]">Assigned Emergency Unit:</span><br />
                <strong className="text-[#0284c7]">{amb.id} ({amb.status})</strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Calculated OSM Dijkstra Route:</span><br />
                <strong>
                  ETA: {amb.eta}
                  {amb.distance_meters ? ` · ${amb.distance_meters}m (${amb.nodes_traversed || '?'} OSM nodes)` : ' · Pending dispatch'}
                </strong>
              </div>
              <div>
                <span className="text-[#666d7a]">Hospital Intake Facility:</span><br />
                <strong className="text-[#c92a2a] flex items-center gap-1">
                  <RiHospitalFill size={14} />
                  <span>{hospitalName} — {hospitalState}</span>
                </strong>
              </div>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="bg-[#f4f3ee] border-t border-[#dad7cb] p-3 flex items-center justify-between text-xs">
          <div className="text-[10px] text-[#5c6370]">
            TEQ CITYPULSE AUDIT LEDGER · RECORDED IN SQLITE
          </div>

          <div className="flex items-center gap-2 print:hidden">
            <button
              onClick={handlePrint}
              className="px-3 py-1.5 bg-[#14171a] hover:bg-[#333] text-white font-bold rounded flex items-center gap-1.5 transition-all shadow"
            >
              <RiPrinterFill size={14} />
              <span>PRINT REPORT</span>
            </button>
            <button
              onClick={onClose}
              className="px-3 py-1.5 bg-[#e5e2d6] hover:bg-[#d6d3c7] text-[#14171a] font-bold rounded transition-all"
            >
              CLOSE
            </button>
          </div>
        </div>

      </div>
    </div>
  );
};

export default IncidentAuditModal;
