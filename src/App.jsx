import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import LiveEventLog from './components/LiveEventLog';
import CityOperationsMap from './components/CityOperationsMap';
import IncidentResponsePanel from './components/IncidentResponsePanel';
import CityPulseStreams from './components/CityPulseStreams';
import DataPipelineFlow from './components/DataPipelineFlow';
import BackendPipelineInternals from './components/BackendPipelineInternals';
import IntersectionSimulation from './components/IntersectionSimulation';
import IncidentAuditModal from './components/IncidentAuditModal';
import CitizenSosModal from './components/CitizenSosModal';
import { generateIncident, generateAmbulance } from './services/mockEngine';
import { useWebSocket } from './hooks/useWebSocket';
import { apiService } from './services/apiService';

function App() {
  const [activeTab, setActiveTab] = useState('live'); // 'live', 'pipeline', 'intersection'
  const [currentTime, setCurrentTime] = useState(new Date().toLocaleTimeString());
  const [incidents, setIncidents] = useState([]);
  const [ambulances, setAmbulances] = useState([]);
  const [events, setEvents] = useState([]);
  const [streamMetrics, setStreamMetrics] = useState(null);
  const [feedbackNotice, setFeedbackNotice] = useState(null);
  const [currentWeather, setCurrentWeather] = useState(null);
  const [isAuditModalOpen, setIsAuditModalOpen] = useState(false);
  const [auditTarget, setAuditTarget] = useState({ incident: null, ambulance: null });
  const [isCitizenSosOpen, setIsCitizenSosOpen] = useState(false);

  // Connect to live real-time WebSocket backend
  const { lastMessage, status: wsStatus } = useWebSocket();

  const showNotification = (msg) => {
    setFeedbackNotice(msg);
    setTimeout(() => setFeedbackNotice(null), 3500);
  };

  // Clock ticker & weather fetcher
  useEffect(() => {
    const clock = setInterval(() => {
      setCurrentTime(new Date().toLocaleTimeString());
    }, 1000);

    // Fetch initial live weather telemetry
    apiService.getCurrentWeather().then(res => {
      if (res && res.weather) setCurrentWeather(res.weather);
    });

    return () => clearInterval(clock);
  }, []);

  // Initialize initial fallback data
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

  // Sync real-time updates from FastAPI WebSocket backend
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
  }, [lastMessage]);

  // Fallback simulation loop (ONLY runs if backend is disconnected)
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

  // Derive the active target incident (or default to latest)
  const selectedIncident = incidents.find(i => i.id === selectedIncidentId) || incidents[0] || null;

  // Handlers for Command Center actions
  const handleDispatch = async (ambulanceId, targetIncident) => {
    const inc = targetIncident || selectedIncident || incidents[0];
    const ambId = ambulanceId || 'AMB-01';

    if (wsStatus === 'connected' && inc) {
      showNotification(`CALCULATING DIJKSTRA ROUTE: Querying OSM graph for ${ambId} ➔ ${inc.road || inc.id}...`);
      const res = await apiService.dispatchAmbulance(ambId, inc.id, inc.lat, inc.lng);
      if (res && res.data) {
        showNotification(`EMERGENCY ACTION: Unit ${ambId} dispatched to ${inc.road} via Dijkstra route (${res.data.eta_minutes} min, ${res.data.distance_meters}m).`);
        return;
      }
    }

    // Fallback if backend offline
    setAmbulances(prev => prev.map(a => {
      if (a.id === ambId) {
        return {
          ...a,
          status: 'Dispatched',
          eta: '3.8 min',
          targetIncident: inc ? { lat: inc.lat, lng: inc.lng } : { lat: 28.5720, lng: 77.2120 }
        };
      }
      return a;
    }));

    showNotification(`EMERGENCY ACTION: Unit ${ambId} dispatched to ${inc?.road || 'Central Delhi'} accident.`);
  };

  const handleDivert = () => {
    showNotification(`AI INSIGHT: Traffic diversion recommendation broadcast to civilian navigation apps around ${selectedIncident?.road || 'Delhi Central'}.`);
  };

  const handleNotifyHospitals = (hospitalName, targetIncident) => {
    const inc = targetIncident || selectedIncident || incidents[0];
    showNotification(`HOSPITAL LINK: ${hospitalName || 'AIIMS Trauma Centre'} alerted. Emergency Bay reserved for ${inc?.id || 'incident'}.`);
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#f0eee6] text-[#14171a] bg-blueprint-grid">
      {/* Top Header & Incident Ticker */}
      <Header 
        activeTab={activeTab} 
        setActiveTab={setActiveTab} 
        currentTime={currentTime}
        backendStatus={wsStatus}
        onOpenCitizenSos={() => setIsCitizenSosOpen(true)}
      />

      {/* Floating Action Toast Notification */}
      {feedbackNotice && (
        <div className="fixed top-24 right-5 z-[2000] bg-[#14171a] text-white px-4 py-2.5 rounded shadow-lg border border-[#333] font-mono text-xs flex items-center gap-2 animate-bounce">
          <span className="w-2 h-2 rounded-full bg-[#00e5ff]" />
          <span>{feedbackNotice}</span>
        </div>
      )}

      {/* Main Workspace Area */}
      <main className="flex-1 p-3 lg:p-4 flex flex-col overflow-x-hidden">
        {activeTab === 'live' && (
          <div className="flex-1 flex flex-col gap-3">
            {/* Top Row: Section 01, 02, 03 */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 flex-1">
              {/* 01 LIVE EVENT LOG */}
              <div className="lg:col-span-3 min-h-[440px] flex flex-col">
                <LiveEventLog events={events} />
              </div>

              {/* 02 CITY OPERATIONS MAP & TRAFFIC PREDICTION */}
              <div className="lg:col-span-6 min-h-[440px] flex flex-col">
                <CityOperationsMap 
                  ambulances={ambulances} 
                  incidents={incidents}
                  selectedIncidentId={selectedIncident?.id}
                  onSelectIncident={setSelectedIncidentId}
                />
              </div>

              {/* 03 INCIDENT RESPONSE */}
              <div className="lg:col-span-3 min-h-[440px] flex flex-col">
                <IncidentResponsePanel 
                  selectedIncident={selectedIncident}
                  incidents={incidents}
                  ambulances={ambulances}
                  onSelectIncident={setSelectedIncidentId}
                  onDispatch={handleDispatch}
                  onDivert={handleDivert}
                  onNotifyHospitals={handleNotifyHospitals}
                  onOpenAudit={(inc, amb) => {
                    setAuditTarget({ incident: inc, ambulance: amb });
                    setIsAuditModalOpen(true);
                  }}
                />
              </div>
            </div>

            {/* Bottom Row: Section 04 (City Pulse) and Section 05 (Data Pipeline) */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">
              <div className="lg:col-span-7">
                <CityPulseStreams streamMetrics={streamMetrics} />
              </div>
              <div className="lg:col-span-5">
                <DataPipelineFlow onOpenPipelineDetails={() => setActiveTab('pipeline')} />
              </div>
            </div>
          </div>
        )}

        {/* Dedicated Developer Showcase Tab: Kafka, Spark, ML, and Decision Engine */}
        {activeTab === 'pipeline' && (
          <div className="flex-1 flex flex-col">
            <BackendPipelineInternals />
          </div>
        )}

        {/* Micro View Tab: Smart Intersection Simulation */}
        {activeTab === 'intersection' && (
          <div className="flex-1 flex flex-col">
            <IntersectionSimulation />
          </div>
        )}
      </main>

      {/* Forensic Incident Audit & Investigation Dossier Modal */}
      <IncidentAuditModal 
        isOpen={isAuditModalOpen}
        onClose={() => setIsAuditModalOpen(false)}
        incident={auditTarget.incident || selectedIncident}
        weather={currentWeather}
        ambulance={auditTarget.ambulance}
      />

      {/* Citizen SOS Emergency Report & NLP Injection Modal */}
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
          showNotification(`🚨 CITIZEN SOS RECEIVED: ${newInc.severity_label.toUpperCase()} at ${newInc.road}. Nearest unit dispatched!`);
        }}
      />
    </div>
  );
}

export default App;
