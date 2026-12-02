import React from 'react';
import {
  RiCloseLine,
  RiEyeFill,
  RiCpuFill,
  RiVideoFill,
  RiRouteFill,
  RiRoadMapFill,
  RiShieldCheckFill,
  RiAlertFill
} from 'react-icons/ri';
import { TbAmbulance } from 'react-icons/tb';
import { API_BASE } from '../services/apiService';

const NodeInspectorModal = ({
  node,
  onClose,
  cctvAnalysis,
  latestPayloads = {},
  trafficSignals = [],
  corridorDelays = [],
  onDispatch,
  onDivert,
  onSignalOverride,
  onOpenYoloTab
}) => {
  if (!node) return null;
  const { type, data } = node;

  const renderCameraView = () => {
    const isActive = cctvAnalysis?.camera_id === data.camera_id;
    const activeData = isActive ? cctvAnalysis : data;
    const calc = activeData.calculation_breakdown || {};
    const pairs = activeData.iou_pairs || [];

    return (
      <div className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-[#14171a] text-white rounded p-3 border border-[#333842]">
            <div className="text-[10px] text-cyan-300 font-bold mb-1.5 flex items-center justify-between">
              <span>LIVE YOLO FRAME ({activeData.video_file || 'Standby'})</span>
              <span>{isActive ? 'ACTIVE STREAM' : 'CACHED STATE'}</span>
            </div>
            {isActive ? (
              <img
                src={`${API_BASE}/api/cctv/frame?raw=false&t=${encodeURIComponent(activeData.frame_num || Date.now())}`}
                alt={data.camera_id}
                className="w-full h-44 object-contain bg-black rounded border border-gray-800"
              />
            ) : (
              <div className="w-full h-44 bg-black/70 rounded border border-gray-800 flex flex-col items-center justify-center text-center p-3 text-[11px] text-gray-300">
                <RiVideoFill size={24} className="text-gray-500 mb-1" />
                <span>Last Scanned Clip: {data.video_file}</span>
                <span className="text-[10px] text-gray-400 mt-1">Frame #{data.frame_num} · Last Seen: {data.last_seen}</span>
              </div>
            )}
          </div>

          <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2">
            <div className="text-xs font-bold text-[#14171a] border-b border-[#eceae0] pb-1">
              HOW THIS CAMERA COMPUTES ANOMALY SCORE
            </div>
            <div className="text-[11px] space-y-1">
              <div>Location: <strong>{data.road}</strong> ({data.lat}, {data.lng})</div>
              <div>Vehicles Detected (YOLOv8n COCO): <strong>{activeData.vehicles_detected ?? 0}</strong></div>
              <div>Max Pairwise Overlap (IoU): <strong className="text-[#c92a2a]">{calc.max_iou_observed ?? activeData.max_iou ?? 0}</strong> (Trigger &gt; {calc.iou_threshold ?? 0.08})</div>
              <div>Final Anomaly Score: <strong className="text-[#c92a2a]">{activeData.anomaly_score ?? 0.15}</strong></div>
            </div>
            <div className="p-2 bg-[#f4f3ee] rounded border border-[#e5e2d6] text-[10px] space-y-1">
              <div className="font-bold text-[#14171a]">Scoring Equation:</div>
              <div>• Base = 0.15</div>
              <div>• Density Rule: if vehicles &gt; 4 → max(score, 0.65)</div>
              <div>• Overlap Rule: if IoU(A,B) &gt; {calc.iou_threshold ?? 0.08} → max(score, 0.88 + min(0.11, 0.1×IoU))</div>
              <div>• Class-Agnostic NMS (`agnostic_nms=True`) prevents duplicate car/bus self-overlap.</div>
            </div>
            {isActive && onOpenYoloTab && (
              <button
                onClick={() => { onClose(); onOpenYoloTab(); }}
                className="w-full py-1.5 bg-[#c92a2a] hover:bg-[#b02525] text-white rounded text-[11px] font-bold"
              >
                OPEN FULL FRAME-BY-FRAME YOLO WORKBENCH ➔
              </button>
            )}
          </div>
        </div>

        {pairs.length > 0 && (
          <div className="bg-white border border-[#d6d3c7] rounded p-3">
            <div className="text-[11px] font-bold mb-1.5">Pairwise IoU = Area(A ∩ B) / (Area(A) + Area(B) - Area(A ∩ B))</div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5 text-[10px]">
              {pairs.slice(0, 4).map((p, idx) => (
                <div key={idx} className={`p-1.5 rounded border ${p.triggered ? 'bg-red-50 border-red-300' : 'bg-[#faf9f5] border-[#e5e2d6]'}`}>
                  <strong>{p.pair}</strong>: {p.intersection_px} / {p.union_px} = <strong>{p.iou.toFixed(4)}</strong> ({p.triggered ? 'TRIGGERED' : 'CLEAR'})
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  const renderIncidentView = () => {
    const ml = data.ml_metadata || {};
    const trace = ml.calculation_trace || {};
    const sev = trace.severity_breakdown || {};
    const rfFeats = trace.rf_input_features || {};
    const unitEtas = trace.candidate_unit_etas || [];
    const fusedTopic = latestPayloads['fused-events'] || {};

    return (
      <div className="space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {/* Card 1: Why Severity & Incident Flag Were Computed */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2">
            <div className="text-xs font-bold text-[#c92a2a] flex items-center gap-1.5 border-b border-[#eceae0] pb-1">
              <RiAlertFill size={15} />
              <span>1. HOW SEVERITY ({data.severity_label}) WAS CALCULATED</span>
            </div>
            <div className="text-[11px] space-y-1">
              <div><strong>Model 1 (Random Forest):</strong> Incident Risk = <strong>{ml.rf_confidence ?? 0}%</strong></div>
              <div><strong>Model 2 (XGBoost SMOTE v2):</strong> Base Class = <strong>{sev.xgb_base_label || ml.xgb_severity || 'Moderate'}</strong></div>
              {sev.xgb_probabilities && (
                <div className="grid grid-cols-4 gap-1 text-[10px] pt-1">
                  {Object.entries(sev.xgb_probabilities).map(([k, v]) => (
                    <div key={k} className="bg-[#f4f3ee] p-1 rounded text-center border border-[#e5e2d6]">
                      <div className="text-[#5c6370]">{k}</div>
                      <strong className="text-[#14171a]">{v}%</strong>
                    </div>
                  ))}
                </div>
              )}
              <div className="p-2 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[10px] space-y-0.5 mt-1">
                <div className="font-bold text-[#0f172a]">Multi-Modal Fusion Decision Rules:</div>
                {(sev.rule_reasons || [`XGBoost + Vision Anomaly (${ml.camera_anomaly_score ?? '—'}) -> ${data.severity_label}`]).map((r, i) => (
                  <div key={i}>• {r}</div>
                ))}
              </div>
            </div>
          </div>

          {/* Card 2: Exact Input Vectors & Spark Fusion */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2">
            <div className="text-xs font-bold text-[#6d28d9] flex items-center gap-1.5 border-b border-[#eceae0] pb-1">
              <RiCpuFill size={15} />
              <span>2. SPARK JOIN & MODEL INPUT VECTOR</span>
            </div>
            <div className="text-[10px] space-y-1">
              <div><strong>Source Pipeline:</strong> {data.source} · Camera: <strong>{ml.camera_id || 'CAM-DEL-IG-01'}</strong></div>
              <div><strong>Kafka Partition / Offset:</strong> {ml.kafka_partition ?? fusedTopic.partition ?? 0} / {ml.kafka_offset ?? fusedTopic.offset ?? '—'}</div>
              <div><strong>LSTM 15m Corridor Forecast:</strong> <strong>{ml.predicted_speed_15m ?? '—'} km/h</strong></div>
              {Object.keys(rfFeats).length > 0 && (
                <div className="p-2 bg-[#f4f3ee] rounded border border-[#e5e2d6] text-[9.5px] grid grid-cols-2 gap-x-2 gap-y-0.5">
                  {Object.entries(rfFeats).slice(0, 10).map(([k, v]) => (
                    <div key={k} className="truncate"><span className="text-[#5c6370]">{k}:</span> <strong>{String(v)}</strong></div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Card 3: Automation vs Operator Intervention + Ambulance Dijkstra Ranking */}
        <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#eceae0] pb-1.5">
            <span className="text-xs font-bold text-[#0284c7] flex items-center gap-1.5">
              <TbAmbulance size={15} />
              <span>3. DIJKSTRA UNIT RANKING & OPERATOR INTERVENTION</span>
            </span>
            <span className={`text-[10px] px-2 py-0.5 rounded font-bold text-white ${
              data.status === 'Auto-Dispatched' ? 'bg-[#15803d]' : 'bg-[#d97706]'
            }`}>
              STATUS: {data.status || 'Candidate'}
            </span>
          </div>

          {unitEtas.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5 text-[10px]">
              {unitEtas.map((u, i) => (
                <div key={u.ambulance_id} className={`p-1.5 rounded border ${i === 0 ? 'bg-blue-50 border-blue-400 font-bold' : 'bg-[#faf9f5] border-[#e5e2d6]'}`}>
                  <div>{u.ambulance_id} {i === 0 ? '★ BEST' : ''}</div>
                  <div className="text-[#0284c7]">{u.eta_minutes} min · {u.distance_meters}m</div>
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-2 pt-1">
            <button
              onClick={() => {
                const unit = ml.recommended_unit || 'AMB-01';
                if (onDispatch) onDispatch(unit, data);
                onClose();
              }}
              className="px-3 py-1.5 bg-[#0284c7] hover:bg-[#0369a1] text-white rounded text-[11px] font-bold"
            >
              APPROVE & DISPATCH {ml.recommended_unit || 'BEST UNIT'} ({ml.recommended_eta_min || '—'} min)
            </button>
            <button
              onClick={() => {
                if (onDivert) onDivert(data.id);
                onClose();
              }}
              className="px-3 py-1.5 bg-[#15803d] hover:bg-[#166534] text-white rounded text-[11px] font-bold"
            >
              COMPUTE & ACTIVATE 35× OSM BYPASS DIVERSION
            </button>
          </div>
        </div>

        {/* Card 4: Affected Intersection Signals & How Traffic Data Feeds Algorithms */}
        <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#eceae0] pb-1.5">
            <span className="text-xs font-bold text-[#15803d]">
              4. INTERSECTION SIGNAL CONTROLLERS &amp; LIVE TRAFFIC DATA LOOP
            </span>
            <span className="text-[9.5px] text-[#5c6370]">
              Traffic -&gt; LSTM -&gt; Kafka/Spark -&gt; Severity &amp; Dijkstra
            </span>
          </div>

          {trafficSignals.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-[10px]">
              {trafficSignals.map((sig) => (
                <div
                  key={sig.id}
                  className={`p-2 rounded border ${
                    sig.preemption_active
                      ? 'bg-emerald-50 border-emerald-400'
                      : sig.diversion_hold
                        ? 'bg-amber-50 border-amber-400'
                        : 'bg-[#faf9f5] border-[#e5e2d6]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1 font-bold">
                    <span className="truncate">{sig.id.replace('SIG-DEL-', '')} · {sig.name}</span>
                    <span className={`px-1 rounded text-[8.5px] text-white ${
                      sig.preemption_active ? 'bg-[#15803d]' : sig.diversion_hold ? 'bg-[#d97706]' : 'bg-[#475569]'
                    }`}>
                      {sig.preemption_active ? 'GREEN WAVE' : sig.diversion_hold ? 'DIVERT' : 'ADAPTIVE'}
                    </span>
                  </div>
                  <div className="mt-1">
                    N/S: <strong className={sig.ns_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{sig.ns_light}</strong> ({sig.ns_queue}) ·{' '}
                    E/W: <strong className={sig.ew_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{sig.ew_light}</strong> ({sig.ew_queue})
                  </div>
                  <div className="text-[9px] text-[#5c6370] mt-0.5 truncate" title={sig.reason}>{sig.reason}</div>
                  {onSignalOverride && (
                    <div className="grid grid-cols-3 gap-1 mt-1.5 text-[8.5px]">
                      <button onClick={() => onSignalOverride('NS', sig.id)} className="py-0.5 bg-[#15803d] text-white rounded font-bold">Force NS</button>
                      <button onClick={() => onSignalOverride('EW', sig.id)} className="py-0.5 bg-[#0284c7] text-white rounded font-bold">Force EW</button>
                      <button onClick={() => onSignalOverride(null, sig.id)} className="py-0.5 bg-[#14171a] text-white rounded font-bold">Auto</button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="p-2 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[10px] space-y-0.5">
            <div className="font-bold text-[#0f172a]">How This Live Traffic Feeds Every Algorithm:</div>
            <div>• <strong>PyTorch LSTM:</strong> Reads live corridor speeds &amp; signal RED queue drag ({corridorDelays[0]?.corridor || 'Delhi'}: {corridorDelays[0]?.current_kmh ?? ml.predicted_speed_15m ?? 35} km/h -&gt; +15m forecast).</div>
            <div>• <strong>Kafka + Spark (`sensor-events` -&gt; `fused-events`):</strong> Streams corridor `speed_drop_pct` ({sev.speed_drop_pct ?? ml.speed_drop_pct ?? 0}%) which escalates XGBoost severity when &gt;= 45%.</div>
            <div>• <strong>OSM Dijkstra:</strong> Penalizes edges near slow traffic corridors (&lt; 650m) &amp; crash radii (&lt; 550m), then switches ahead intersections to <strong>GREEN WAVE</strong>.</div>
          </div>
        </div>
      </div>
    );
  };

  const renderAmbulanceView = () => {
    const tr = data.dijkstra_trace || {};
    return (
      <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-3 text-xs">
        <div className="font-bold text-[#0284c7] flex items-center gap-1.5 border-b border-[#eceae0] pb-1.5">
          <RiRouteFill size={16} />
          <span>AMBULANCE {data.id} — OSM DIJKSTRA ROUTING BREAKDOWN</span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
          <div className="bg-[#f4f3ee] p-2 rounded">Status: <strong>{data.status}</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">ETA: <strong>{data.eta}</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">Distance: <strong>{data.distance_meters ?? tr.distance_meters ?? 'Patrolling'} m</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">OSM Nodes: <strong>{data.nodes_traversed ?? tr.nodes_traversed ?? '—'}</strong></div>
        </div>
        <div className="p-2.5 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[11px] space-y-1">
          <div className="font-bold">Dynamic Edge Weighting Equation (6,792 Nodes / 16,650 Edges):</div>
          <code className="block bg-white p-1.5 rounded border text-[10px]">
            Weight(edge) = (Length_m / max(Speed_kmh × 0.27778, 2.0)) × RainFriction({tr.rain_friction_factor ?? 1.0}) × IncidentPenalty
          </code>
          <div className="text-[10px] text-[#5c6370]">
            Predicted Corridor Speed: <strong>{tr.predicted_corridor_speed_kmh ?? 35.0} km/h</strong> · Penalized Edges Near Incidents: <strong>{tr.penalized_edges ?? 0}</strong>
          </div>
        </div>
      </div>
    );
  };

  const renderCorridorView = () => {
    const hist = data.history_5_steps || [];
    return (
      <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-3 text-xs">
        <div className="font-bold text-[#d97706] flex items-center gap-1.5 border-b border-[#eceae0] pb-1.5">
          <RiRoadMapFill size={16} />
          <span>CORRIDOR {data.corridor} — PYTORCH LSTM FORECAST BREAKDOWN</span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
          <div className="bg-[#f4f3ee] p-2 rounded">Free-Flow: <strong>{data.free_flow_kmh ?? 48} km/h</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">Current: <strong>{data.current_kmh} km/h</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">LSTM +15m: <strong className="text-[#0284c7]">{data.lstm_15m_kmh} km/h</strong></div>
          <div className="bg-[#f4f3ee] p-2 rounded">Est Delay: <strong className="text-[#c92a2a]">+{data.delay_minutes} min</strong></div>
        </div>
        <div className="p-2.5 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[11px] space-y-1.5">
          <div className="font-bold">Exact 5-Timestep Input Tensor Fed Into `TrafficLSTM` (normalized by / 100.0):</div>
          <code className="block bg-white p-1.5 rounded border text-[10px]">
            X_recent_5_kmh = [{hist.join(', ')}] → PyTorch 2-Layer LSTM (hidden=48) → {data.lstm_15m_kmh} km/h
          </code>
          <div className="font-bold pt-1">Derived Corridor Travel Delay Equation (3 km corridor length):</div>
          <code className="block bg-white p-1.5 rounded border text-[10px]">
            {data.delay_formula || `Delay = (3.0 / ${data.lstm_15m_kmh} - 3.0 / ${data.free_flow_kmh || 48}) * 60 = +${data.delay_minutes} min`}
          </code>
        </div>
      </div>
    );
  };

  const renderSignalView = () => (
    <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-3 text-xs">
      <div className="flex items-center justify-between border-b border-[#eceae0] pb-1.5">
        <span className="font-bold text-[#15803d]">INTERSECTION SIGNAL {data.id} — {data.name}</span>
        <span className={`px-2 py-0.5 rounded text-[10px] font-bold text-white ${
          data.preemption_active ? 'bg-[#15803d]' : data.diversion_hold ? 'bg-[#d97706]' : 'bg-[#0284c7]'
        }`}>
          {data.mode_label}
        </span>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
        <div className="bg-[#f4f3ee] p-2 rounded">N/S Phase: <strong className={data.ns_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{data.ns_light}</strong></div>
        <div className="bg-[#f4f3ee] p-2 rounded">E/W Phase: <strong className={data.ew_light === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}>{data.ew_light}</strong></div>
        <div className="bg-[#f4f3ee] p-2 rounded">N/S vs E/W Queue: <strong>{data.ns_queue} vs {data.ew_queue}</strong></div>
        <div className="bg-[#f4f3ee] p-2 rounded">LSTM Speed: <strong>{data.lstm_speed_kmh} km/h</strong></div>
      </div>
      <div className="p-2.5 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[11px] space-y-1">
        <div className="font-bold">Signal Priority Controller Decision:</div>
        <div>{data.reason}</div>
        <div className="text-[10px] text-[#5c6370]">
          Hierarchy: 1) Green-Wave Preemption (within 650m of a Dispatched Ambulance Dijkstra Path) → 2) Operator Override → 3) Diversion Hold (within 550m of Crash when Bypass Active) → 4) Adaptive Queue Balancing.
        </div>
      </div>
      {onSignalOverride && (
        <div className="flex flex-wrap gap-2">
          <button onClick={() => { onSignalOverride('NS', data.id); onClose(); }} className="px-3 py-1.5 bg-[#15803d] text-white rounded text-[11px] font-bold">Force N/S GREEN</button>
          <button onClick={() => { onSignalOverride('EW', data.id); onClose(); }} className="px-3 py-1.5 bg-[#0284c7] text-white rounded text-[11px] font-bold">Force E/W GREEN</button>
          <button onClick={() => { onSignalOverride(null, data.id); onClose(); }} className="px-3 py-1.5 bg-[#14171a] text-white rounded text-[11px] font-bold">Resume Auto AI</button>
        </div>
      )}
    </div>
  );

  return (
    <div className="fixed inset-0 z-[3200] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="w-full max-w-4xl bg-[#fcfbf9] border-2 border-[#14171a] shadow-2xl font-mono text-[#14171a] max-h-[90vh] flex flex-col overflow-hidden">
        <div className="bg-[#14171a] text-white px-4 py-3 flex items-center justify-between border-b-2 border-[#0284c7]">
          <div className="flex items-center gap-2.5">
            <RiEyeFill className="text-[#00e5ff]" size={18} />
            <div>
              <div className="text-[10px] uppercase tracking-widest text-gray-400">
                GOD&apos;S EYE CALCULATION & DECISION INSPECTOR
              </div>
              <div className="text-sm font-bold">
                {type.toUpperCase()} NODE: {data.camera_id || data.id || data.corridor}
              </div>
            </div>
          </div>
          <button onClick={onClose} className="p-1.5 bg-[#374151] hover:bg-[#4b5563] text-white rounded">
            <RiCloseLine size={18} />
          </button>
        </div>

        <div className="p-4 overflow-y-auto bg-[#f4f3ee] space-y-3">
          {type === 'camera' && renderCameraView()}
          {type === 'incident' && renderIncidentView()}
          {type === 'ambulance' && renderAmbulanceView()}
          {type === 'corridor' && renderCorridorView()}
          {type === 'signal' && renderSignalView()}
          <div className="text-[10px] text-[#5c6370] flex items-center gap-1.5 pt-1">
            <RiShieldCheckFill className="text-[#15803d]" size={13} />
            <span>Every score above is computed live on backend startup models, OSMnx graph weights, or YOLOv8n frames.</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default NodeInspectorModal;
