import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import LiveEventLog from './components/LiveEventLog';
import CityOperationsMap from './components/CityOperationsMap';
import IncidentResponsePanel from './components/IncidentResponsePanel';
import CityPulseStreams from './components/CityPulseStreams';
import DataPipelineFlow from './components/DataPipelineFlow';
import BackendPipelineInternals from './components/BackendPipelineInternals';
import IntersectionSimulation from './components/IntersectionSimulation';
import YoloVideoInspector from './components/YoloVideoInspector';
import IncidentAuditModal from './components/IncidentAuditModal';
import CitizenSosModal from './components/CitizenSosModal';
import NodeInspectorModal from './components/NodeInspectorModal';
import { generateIncident, generateAmbulance } from './services/mockEngine';
import { useWebSocket } from './hooks/useWebSocket';
import { apiService } from './services/apiService';

function App() {
  const [activeTab, setActiveTab] = useState('live'); // 'live', 'pipeline', 'intersection', 'yolo'
  const [currentTime, setCurrentTime] = useState(new Date().toLocaleTimeString());
  const [incidents, setIncidents] = useState([]);
  const [ambulances, setAmbulances] = useState([]);
  const [events, setEvents] = useState([]);
  const [streamMetrics, setStreamMetrics] = useState(null);
  const [cctvAnalysis, setCctvAnalysis] = useState(null);
  const [cameras, setCameras] = useState([]);
  const [demoState, setDemoState] = useState(null);
  const [latestPayloads, setLatestPayloads] = useState({});
  const [inspectedNode, setInspectedNode] = useState(null);
  const [activeDiversion, setActiveDiversion] = useState(null);
  const [intersectionState, setIntersectionState] = useState(null);
  const [trafficSignals, setTrafficSignals] = useState([]);
  const [corridorRoadPaths, setCorridorRoadPaths] = useState([]);
  const [corridorDelays, setCorridorDelays] = useState([]);
  const [predictionCurve, setPredictionCurve] = useState([]);
  const [feedbackNotice, setFeedbackNotice] = useState(null);
  const [currentWeather, setCurrentWeather] = useState(null);
  const [isAuditModalOpen, setIsAuditModalOpen] = useState(false);
  const [auditTarget, setAuditTarget] = useState({ incident: null, ambulance: null });
  const [isCitizenSosOpen, setIsCitizenSosOpen] = useState(false);

  const { lastMessage, status: wsStatus } = useWebSocket();

  const showNotification = (msg) => {
    setFeedbackNotice(msg);
    setTimeout(() => setFeedbackNotice(null), 4000);
  };

  // Clock ticker & initial weather / CCTV state fetch
  useEffect(() => {
    const clock = setInterval(() => {
      setCurrentTime(new Date().toLocaleTimeString());
    }, 1000);

    apiService.getCurrentWeather().then(res => {
      if (res && res.weather) setCurrentWeather(res.weather);
    });
    apiService.getCctvCurrent().then(res => {
      if (res && res.data) setCctvAnalysis(res.data);
    });

    return () => clearInterval(clock);
  }, []);

  // Initialize offline fallback data before first WebSocket snapshot
  useEffect(() => {
    const initialIncidents = [generateIncident(101), generateIncident(102)];
    const initialAmbulances = [
      generateAmbulance(1),
      generateAmbulance(2),
      generateAmbulance(3),
      generateAmbulance(4),
      generateAmbulance(5)
    ];
    setIncidents(initialIncidents);
    setAmbulances(initialAmbulances);
  }, []);

  // Sync live updates from FastAPI WebSocket backend
  useEffect(() => {
    if (!lastMessage) return;

    if (lastMessage.ambulances && Array.isArray(lastMessage.ambulances)) {
      setAmbulances(lastMessage.ambulances);
    }
    if (lastMessage.incidents && Array.isArray(lastMessage.incidents)) {
      setIncidents(lastMessage.incidents);
    }
    if (lastMessage.events && Array.isArray(lastMessage.events)) {
      setEvents(lastMessage.events);
    }
    if (lastMessage.metrics) {
      setStreamMetrics(lastMessage.metrics);
    }
    if (lastMessage.cctv_analysis) {
      setCctvAnalysis(lastMessage.cctv_analysis);
    }
    if (lastMessage.cameras) {
      setCameras(lastMessage.cameras);
    }
    if (lastMessage.demo_state) {
      setDemoState(lastMessage.demo_state);
    }
    if (lastMessage.latest_kafka_payloads) {
      setLatestPayloads(lastMessage.latest_kafka_payloads);
    }
    if (lastMessage.active_diversion !== undefined) {
      setActiveDiversion(lastMessage.active_diversion);
    }
    if (lastMessage.intersection_state) {
      setIntersectionState(lastMessage.intersection_state);
    }
    if (lastMessage.traffic_signals && Array.isArray(lastMessage.traffic_signals)) {
      setTrafficSignals(lastMessage.traffic_signals);
    }
    if (lastMessage.corridor_road_paths && Array.isArray(lastMessage.corridor_road_paths)) {
      setCorridorRoadPaths(lastMessage.corridor_road_paths);
    }
    if (lastMessage.corridor_delays) {
      setCorridorDelays(lastMessage.corridor_delays);
    }
    if (lastMessage.prediction_curve) {
      setPredictionCurve(lastMessage.prediction_curve);
    }
  }, [lastMessage]);

  // Offline-only fallback movement loop
  useEffect(() => {
    if (wsStatus === 'connected') return;

    const timer = setInterval(() => {
      setAmbulances(prev => prev.map(amb => {
        if (amb.status === 'Patrolling') {
          return {
            ...amb,
            lat: amb.lat + (Math.random() - 0.5) * 0.001,
            lng: amb.lng + (Math.random() - 0.5) * 0.001
          };
        } else if (amb.targetIncident) {
          const dLat = amb.targetIncident.lat - amb.lat;
          const dLng = amb.targetIncident.lng - amb.lng;
          const dist = Math.sqrt(dLat * dLat + dLng * dLng);
          if (dist < 0.002 || isNaN(dist)) {
            return { ...amb, status: 'Patrolling', targetIncident: null, eta: 'On Scene' };
          }
          return {
            ...amb,
            lat: amb.lat + (dLat / dist) * 0.003,
            lng: amb.lng + (dLng / dist) * 0.003,
            eta: `${Math.max(1, Math.round(dist * 600))} min`
          };
        }
        return amb;
      }));
    }, 3000);

    return () => clearInterval(timer);
  }, [wsStatus]);

  const [selectedIncidentId, setSelectedIncidentId] = useState(null);
  const [selectedCameraId, setSelectedCameraId] = useState(null);
  const selectedIncident = incidents.find(i => i.id === selectedIncidentId) || incidents[0] || null;
  const selectedCamera = cameras.find(c => c.camera_id === selectedCameraId) || null;

  const handleDispatch = async (ambulanceId, targetIncident) => {
    const inc = targetIncident || selectedIncident || incidents[0];
    const ambId = ambulanceId || 'AMB-01';

    if (wsStatus === 'connected' && inc) {
      showNotification(`CALCULATING DIJKSTRA ROUTE: Querying OSM graph for ${ambId} ➔ ${inc.road || inc.id}...`);
      const res = await apiService.dispatchAmbulance(ambId, inc.id, inc.lat, inc.lng);
      if (res && res.data) {
        showNotification(`DISPATCHED: ${ambId} -> ${inc.road} (${res.data.eta_minutes} min, ${res.data.distance_meters}m across ${res.data.nodes_traversed} OSM nodes).`);
        return;
      }
    }

    setAmbulances(prev => prev.map(a => {
      if (a.id === ambId) {
        return {
          ...a,
          status: 'Dispatched',
          eta: '3.8 min',
          targetIncident: inc ? { lat: inc.lat, lng: inc.lng } : { lat: 28.6129, lng: 77.2295 }
        };
      }
      return a;
    }));
    showNotification(`FALLBACK DISPATCH: Unit ${ambId} dispatched.`);
  };

  const handleDivert = async (incidentId) => {
    if (wsStatus === 'connected') {
      const res = await apiService.triggerDiversion(incidentId || selectedIncident?.id);
      if (res?.status === 'success' && res.data) {
        setActiveDiversion(res.data);
        showNotification(`OSM DIVERSION PLOTTED: ${res.data.distance_meters}m bypass around ${res.data.road} (${res.data.nodes_traversed} nodes, ${res.data.penalized_edges} blocked edges avoided).`);
        return;
      }
    }
    showNotification('Backend offline — connect backend to compute OSM diversion path.');
  };

  const handleNotifyHospitals = async (hospitalName, targetIncident) => {
    const inc = targetIncident || selectedIncident || incidents[0];
    if (wsStatus === 'connected' && inc?.id) {
      const res = await apiService.notifyHospital(inc.id, hospitalName || 'AIIMS Trauma Centre');
      if (res?.status === 'success') {
        showNotification(`HOSPITAL LINK SAVED: ${res.hospital} reserved bay for ${inc.id}.`);
        return;
      }
    }
    showNotification(`HOSPITAL LINK: ${hospitalName || 'AIIMS Trauma Centre'} alerted.`);
  };

  const handleDemoControl = async (action, extra = {}) => {
    const res = await apiService.controlDemo({ action, ...extra });
    if (res?.status === 'success') {
      if (res.demo_state) setDemoState(res.demo_state);
      if (res.intersection_state) setIntersectionState(res.intersection_state);
      if (res.traffic_signals && Array.isArray(res.traffic_signals)) {
        setTrafficSignals(res.traffic_signals);
      }
      if (action === 'advance_time') {
        showNotification(`TIME ADVANCED +${extra.minutes || 5}m -> Sim Clock ${res.demo_state?.sim_time}`);
      } else if (action === 'trigger_crash') {
        showNotification('CRASH CLIP TRIGGERED: YOLO + Kafka + Spark pipeline evaluating frame...');
      } else if (action === 'toggle_auto_dispatch') {
        showNotification(res.demo_state?.auto_dispatch_enabled ? 'AUTO-DISPATCH ENABLED' : 'OPERATOR APPROVAL MODE ACTIVE');
      } else if (action === 'set_speed') {
        showNotification(`DEMO LOOP SPEED SET TO ${res.demo_state?.demo_speed_multiplier}x`);
      } else if (action === 'signal_override') {
        showNotification(extra.axis ? `SIGNAL OVERRIDE: ${extra.axis} forced GREEN` : 'SIGNAL CONTROLLER RESUMED AUTO AI');
      }
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#f0eee6] text-[#14171a] bg-blueprint-grid">
      <Header
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        currentTime={currentTime}
        backendStatus={wsStatus}
        onOpenCitizenSos={() => setIsCitizenSosOpen(true)}
        incidents={incidents}
        events={events}
        streamMetrics={streamMetrics}
        demoState={demoState}
        onDemoControl={handleDemoControl}
      />

      {feedbackNotice && (
        <div className="fixed top-24 right-5 z-[2000] bg-[#14171a] text-white px-4 py-2.5 rounded shadow-lg border border-[#333] font-mono text-xs flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[#00e5ff]" />
          <span>{feedbackNotice}</span>
        </div>
      )}

      <main className="flex-1 p-3 lg:p-4 flex flex-col overflow-x-hidden">
        {activeTab === 'live' && (
          <div className="flex-1 flex flex-col gap-3">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 flex-1">
              <div className="lg:col-span-3 min-h-[440px] flex flex-col">
                <LiveEventLog events={events} />
              </div>

              <div className="lg:col-span-6 min-h-[440px] flex flex-col">
                <CityOperationsMap
                  ambulances={ambulances}
                  incidents={incidents}
                  cameras={cameras}
                  trafficSignals={trafficSignals}
                  corridorRoadPaths={corridorRoadPaths}
                  selectedIncidentId={selectedIncident?.id}
                  onSelectIncident={(id) => {
                    setSelectedCameraId(null);
                    setSelectedIncidentId(id);
                  }}
                  onSelectCamera={(camId) => setSelectedCameraId(camId)}
                  onInspectNode={setInspectedNode}
                  onSignalOverride={(axis, signalId) => handleDemoControl('signal_override', { axis, signal_id: signalId })}
                  activeDiversion={activeDiversion}
                  corridorDelays={corridorDelays}
                  predictionCurve={predictionCurve}
                  speedMultiplier={demoState?.demo_speed_multiplier || 1}
                />
              </div>

              <div className="lg:col-span-3 min-h-[440px] flex flex-col">
                <IncidentResponsePanel
                  selectedIncident={selectedIncident}
                  selectedCamera={selectedCamera}
                  incidents={incidents}
                  ambulances={ambulances}
                  demoState={demoState}
                  onSelectIncident={(id) => {
                    setSelectedCameraId(null);
                    setSelectedIncidentId(id);
                  }}
                  onClearSelectedCamera={() => setSelectedCameraId(null)}
                  onDispatch={handleDispatch}
                  onDivert={handleDivert}
                  onNotifyHospitals={handleNotifyHospitals}
                  onOpenAudit={(inc, amb) => {
                    setAuditTarget({ incident: inc, ambulance: amb });
                    setIsAuditModalOpen(true);
                  }}
                  onOpenYoloInspector={() => setActiveTab('yolo')}
                  onInspectIncident={(inc) => setInspectedNode({ type: 'incident', data: inc })}
                  onInspectCamera={(cam) => setInspectedNode({ type: 'camera', data: cam })}
                  cctvAnalysis={cctvAnalysis}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">
              <div className="lg:col-span-7">
                <CityPulseStreams
                  streamMetrics={streamMetrics}
                  intersectionState={intersectionState}
                  cctvAnalysis={cctvAnalysis}
                  latestPayloads={latestPayloads}
                />
              </div>
              <div className="lg:col-span-5">
                <DataPipelineFlow
                  onOpenPipelineDetails={() => setActiveTab('pipeline')}
                  streamMetrics={streamMetrics}
                />
              </div>
            </div>
          </div>
        )}

        {activeTab === 'pipeline' && (
          <div className="flex-1 flex flex-col">
            <BackendPipelineInternals
              streamMetrics={streamMetrics}
              cctvAnalysis={cctvAnalysis}
              onOpenYoloInspector={() => setActiveTab('yolo')}
            />
          </div>
        )}

        {activeTab === 'intersection' && (
          <div className="flex-1 flex flex-col">
            <IntersectionSimulation
              intersectionState={intersectionState}
              trafficSignals={trafficSignals}
              corridorRoadPaths={corridorRoadPaths}
              ambulances={ambulances}
              incidents={incidents}
              activeDiversion={activeDiversion}
              corridorDelays={corridorDelays}
              speedMultiplier={demoState?.demo_speed_multiplier || 1}
              onSignalOverride={(axis, signalId) => handleDemoControl('signal_override', { axis, signal_id: signalId })}
              onDivert={handleDivert}
              onDispatch={handleDispatch}
            />
          </div>
        )}

        {activeTab === 'yolo' && (
          <div className="flex-1 flex flex-col">
            <YoloVideoInspector liveCctvAnalysis={cctvAnalysis} />
          </div>
        )}
      </main>

      <NodeInspectorModal
        node={inspectedNode}
        onClose={() => setInspectedNode(null)}
        cctvAnalysis={cctvAnalysis}
        latestPayloads={latestPayloads}
        trafficSignals={trafficSignals}
        corridorDelays={corridorDelays}
        onDispatch={handleDispatch}
        onDivert={handleDivert}
        onSignalOverride={(axis, signalId) => handleDemoControl('signal_override', { axis, signal_id: signalId })}
        onOpenYoloTab={() => setActiveTab('yolo')}
      />

      <IncidentAuditModal
        isOpen={isAuditModalOpen}
        onClose={() => setIsAuditModalOpen(false)}
        incident={auditTarget.incident || selectedIncident}
        weather={currentWeather}
        ambulance={auditTarget.ambulance}
        cctvAnalysis={cctvAnalysis}
      />

      <CitizenSosModal
        isOpen={isCitizenSosOpen}
        onClose={() => setIsCitizenSosOpen(false)}
        onIncidentInjected={(newInc, dispatchData) => {
          setIncidents(prev => [newInc, ...prev]);
          setSelectedIncidentId(newInc.id);
          if (dispatchData && dispatchData.ambulance_id) {
            setAmbulances(prev => prev.map(a => {
              if (a.id === dispatchData.ambulance_id) {
                return {
                  ...a,
                  status: 'Dispatched',
                  eta: `${dispatchData.eta_minutes} min`,
                  targetIncident: { lat: newInc.lat, lng: newInc.lng, id: newInc.id }
                };
              }
              return a;
            }));
          }
          showNotification(`CITIZEN SOS: ${newInc.severity_label.toUpperCase()} at ${newInc.road}. Nearest unit dispatched.`);
        }}
      />
    </div>
  );
}

export default App;
