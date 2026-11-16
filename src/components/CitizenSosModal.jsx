import React, { useState } from 'react';
import { 
  RiAlertFill, 
  RiCloseLine, 
  RiSendPlaneFill, 
  RiMapPin2Fill, 
  RiBroadcastFill,
  RiCheckDoubleFill,
  RiCpuLine,
  RiRouteFill
} from 'react-icons/ri';
import { TbAmbulance } from 'react-icons/tb';

const PRESET_SCENARIOS = [
  {
    title: "Fatal Ring Road Multi-Car Pileup",
    text: "Severe 4-car high-speed pileup on Ring Road near AIIMS flyover. One vehicle flipped, heavy fuel leakage and trapped passengers bleeding.",
    road: "Ring Road - Moolchand",
    lat: 28.5670,
    lng: 77.2340,
    expected: "Critical (Level 4)"
  },
  {
    title: "Bus Breakdown & Bottleneck",
    text: "DTC electric bus broken down in center lane near Barakhamba crossing. Moderate traffic bottleneck, no structural damage or casualties.",
    road: "Barakhamba Road",
    lat: 28.6295,
    lng: 77.2285,
    expected: "Moderate (Level 2)"
  },
  {
    title: "Hydroplaning Crash in Rain",
    text: "Sedan spun out and collided into median barrier near India Gate circle. Slippery wet road surface, driver shaken but responsive.",
    road: "India Gate Roundabout",
    lat: 28.6129,
    lng: 77.2295,
    expected: "Severe (Level 3)"
  }
];

const DELHI_LANDMARKS = [
  { name: "Connaught Place Radial 1", lat: 28.6315, lng: 77.2167 },
  { name: "AIIMS Trauma Centre Approach", lat: 28.5672, lng: 77.2100 },
  { name: "India Gate Roundabout", lat: 28.6129, lng: 77.2295 },
  { name: "Dhaula Kuan Flyover", lat: 28.5916, lng: 77.1615 },
  { name: "Ring Road - Moolchand", lat: 28.5670, lng: 77.2340 },
  { name: "Barakhamba Road", lat: 28.6295, lng: 77.2285 },
  { name: "Lodhi Road Junction", lat: 28.5890, lng: 77.2210 }
];

const CitizenSosModal = ({ isOpen, onClose, onIncidentInjected }) => {
  const [reportText, setReportText] = useState("");
  const [selectedLandmark, setSelectedLandmark] = useState(DELHI_LANDMARKS[0]);
  const [autoDispatch, setAutoDispatch] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [resultData, setResultData] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  if (!isOpen) return null;

  const handleSelectPreset = (scenario) => {
    setReportText(scenario.text);
    const landmark = DELHI_LANDMARKS.find(l => l.name === scenario.road) || {
      name: scenario.road,
      lat: scenario.lat,
      lng: scenario.lng
    };
    setSelectedLandmark(landmark);
    setResultData(null);
    setErrorMsg("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!reportText.trim()) {
      setErrorMsg("Please enter an incident description or select a preset scenario.");
      return;
    }

    setIsSubmitting(true);
    setErrorMsg("");

    try {
      const response = await fetch("http://127.0.0.1:8000/api/incidents/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: reportText.trim(),
          road: selectedLandmark.name,
          lat: selectedLandmark.lat,
          lng: selectedLandmark.lng,
          auto_dispatch: autoDispatch
        })
      });

      if (!response.ok) {
        throw new Error(`Server returned HTTP ${response.status}`);
      }

      const data = await response.json();
      setResultData(data);

      if (onIncidentInjected && data.incident) {
        onIncidentInjected(data.incident, data.dispatch);
      }
    } catch (err) {
      console.error("SOS Injection failed:", err);
      setErrorMsg(`Failed to broadcast SOS: ${err.message}. Ensure backend is running.`);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[3500] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 overflow-y-auto font-mono">
      <div className="relative w-full max-w-3xl bg-[#0f1215] border-2 border-[#e03131] shadow-[0_0_40px_rgba(224,49,49,0.3)] text-gray-200 my-6 flex flex-col overflow-hidden">
        
        {/* Header Banner */}
        <div className="bg-[#1a0c0c] border-b border-[#e03131] px-5 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="flex h-3 w-3 relative">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-3 w-3 bg-red-500"></span>
            </span>
            <div>
              <div className="text-xs uppercase tracking-widest text-red-400 font-bold flex items-center gap-1.5">
                <RiBroadcastFill className="text-red-400" />
                Live Citizen Emergency Ingestion Channel
              </div>
              <div className="text-sm font-bold text-white tracking-wide">
                CITIZEN SOS // NLP MODEL INFERENCE & DISPATCH TRIGGER
              </div>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="p-1 text-gray-400 hover:text-white hover:bg-white/10 rounded transition-colors"
          >
            <RiCloseLine className="text-xl" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-5 space-y-4 max-h-[82vh] overflow-y-auto">
          
          {/* Preset Buttons */}
          <div>
            <div className="text-xs text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1">
              <RiCpuLine className="text-amber-400" /> Quick-Test Preset Scenarios (Viva Demo):
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
              {PRESET_SCENARIOS.map((sc, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => handleSelectPreset(sc)}
                  className="text-left p-2.5 bg-[#171b20] hover:bg-[#20262d] border border-gray-800 hover:border-red-500/50 rounded transition-all text-xs group"
                >
                  <div className="font-bold text-red-300 group-hover:text-red-200 truncate">
                    {sc.title}
                  </div>
                  <div className="text-[10px] text-gray-400 mt-1 flex justify-between">
                    <span>{sc.road}</span>
                    <span className="text-amber-400">{sc.expected}</span>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            
            {/* Input Textarea */}
            <div>
              <label className="block text-xs uppercase text-gray-300 font-bold mb-1.5">
                Bystander / Citizen Emergency Voice-to-Text Report:
              </label>
              <textarea
                rows={3}
                value={reportText}
                onChange={(e) => setReportText(e.target.value)}
                placeholder="Type or paste emergency dispatch text (e.g. Severe collision near AIIMS, car overturned with smoke, trapped victims)..."
                className="w-full bg-[#161a1f] border border-gray-700 focus:border-red-500 text-sm text-white p-3 rounded outline-none placeholder-gray-500 transition-colors"
              />
              <div className="text-[11px] text-gray-400 mt-1 flex justify-between">
                <span>Model 4: TF-IDF vectorizer + Logistic Sigmoid Classifier</span>
                <span>{reportText.length} chars</span>
              </div>
            </div>

            {/* Location Selector */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs uppercase text-gray-300 font-bold mb-1 flex items-center gap-1">
                  <RiMapPin2Fill className="text-red-400" /> Delhi Corridor / Landmark:
                </label>
                <select
                  value={selectedLandmark.name}
                  onChange={(e) => {
                    const lm = DELHI_LANDMARKS.find(l => l.name === e.target.value);
                    if (lm) setSelectedLandmark(lm);
                  }}
                  className="w-full bg-[#161a1f] border border-gray-700 text-xs text-white p-2.5 rounded outline-none focus:border-red-500"
                >
                  {DELHI_LANDMARKS.map((lm, i) => (
                    <option key={i} value={lm.name}>
                      {lm.name} ({lm.lat}, {lm.lng})
                    </option>
                  ))}
                </select>
              </div>

              {/* Auto Dispatch Toggle */}
              <div className="flex flex-col justify-end">
                <label className="flex items-center gap-2 p-2.5 bg-[#161a1f] border border-gray-700 rounded cursor-pointer hover:border-gray-600 transition-colors">
                  <input
                    type="checkbox"
                    checked={autoDispatch}
                    onChange={(e) => setAutoDispatch(e.target.checked)}
                    className="accent-red-500 h-4 w-4"
                  />
                  <div className="text-xs">
                    <span className="font-bold text-white flex items-center gap-1">
                      <TbAmbulance className="text-red-400 text-base" /> Auto-Dispatch Nearest Ambulance
                    </span>
                    <span className="text-[10px] text-gray-400 block">
                      Calculates Dijkstra routing on 6.7k OSM nodes immediately
                    </span>
                  </div>
                </label>
              </div>
            </div>

            {errorMsg && (
              <div className="p-2.5 bg-red-950/60 border border-red-800 text-xs text-red-300 rounded">
                {errorMsg}
              </div>
            )}

            {/* Submit Action */}
            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-3 bg-[#e03131] hover:bg-[#c92a2a] disabled:bg-gray-700 text-white font-bold text-xs uppercase tracking-widest flex items-center justify-center gap-2 transition-all shadow-lg shadow-red-950"
            >
              {isSubmitting ? (
                <>
                  <span className="animate-spin inline-block h-4 w-4 border-2 border-white border-t-transparent rounded-full"></span>
                  Processing NLP Classification & Dijkstra Routing...
                </>
              ) : (
                <>
                  <RiSendPlaneFill className="text-base" />
                  Run NLP Inference & Inject Real-Time Incident
                </>
              )}
            </button>
          </form>

          {/* Real-Time Result Telemetry Card */}
          {resultData && resultData.incident && (
            <div className="mt-4 p-4 bg-[#141a18] border-2 border-[#2b8a3e] rounded space-y-3 animate-fade-in">
              <div className="flex items-center justify-between border-b border-[#2b8a3e]/40 pb-2">
                <div className="flex items-center gap-2 text-xs font-bold text-green-400 uppercase">
                  <RiCheckDoubleFill className="text-base text-green-400" />
                  Incident Injected & Persisted to SQLite DB
                </div>
                <span className="px-2 py-0.5 bg-red-900/60 text-red-300 text-[10px] font-bold border border-red-700">
                  {resultData.incident.severity_label.toUpperCase()} (LEVEL {resultData.incident.severity})
                </span>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs">
                <div className="bg-black/30 p-2 border border-gray-800">
                  <div className="text-[10px] text-gray-400 uppercase">Case ID</div>
                  <div className="font-bold text-white">{resultData.incident.id}</div>
                </div>
                <div className="bg-black/30 p-2 border border-gray-800">
                  <div className="text-[10px] text-gray-400 uppercase">NLP Urgency</div>
                  <div className="font-bold text-amber-300">
                    {resultData.incident.ml_metadata?.nlp_confidence}%
                  </div>
                </div>
                <div className="bg-black/30 p-2 border border-gray-800">
                  <div className="text-[10px] text-gray-400 uppercase">RF Confidence</div>
                  <div className="font-bold text-green-300">
                    {resultData.incident.ml_metadata?.rf_confidence}%
                  </div>
                </div>
                <div className="bg-black/30 p-2 border border-gray-800">
                  <div className="text-[10px] text-gray-400 uppercase">Speed Forecast</div>
                  <div className="font-bold text-blue-300">
                    {resultData.incident.ml_metadata?.predicted_speed_15m} km/h
                  </div>
                </div>
              </div>

              {resultData.dispatch && (
                <div className="bg-[#1c241f] p-2.5 border border-green-700/60 rounded flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <TbAmbulance className="text-green-400 text-lg" />
                    <div>
                      <span className="font-bold text-white">Ambulance {resultData.dispatch.ambulance_id}</span>
                      <span className="text-gray-300 ml-2">Dispatched via Dijkstra</span>
                    </div>
                  </div>
                  <div className="text-right">
                    <span className="text-green-300 font-bold">{resultData.dispatch.eta_minutes} min</span>
                    <span className="text-[10px] text-gray-400 block">{resultData.dispatch.distance_meters}m</span>
                  </div>
                </div>
              )}
            </div>
          )}

        </div>

        {/* Footer */}
        <div className="bg-[#14171a] px-5 py-2.5 border-t border-gray-800 flex justify-between items-center text-[11px] text-gray-400">
          <span>Connected: FastAPI `/api/incidents/report` + WebSockets `/ws/telemetry`</span>
          <button 
            type="button"
            onClick={onClose}
            className="text-gray-400 hover:text-white underline text-xs"
          >
            Close Dialog
          </button>
        </div>

      </div>
    </div>
  );
};

export default CitizenSosModal;
