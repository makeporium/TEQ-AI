import React, { useState, useEffect } from 'react';
import {
  RiDatabase2Fill,
  RiCpuFill,
  RiBrainFill,
  RiRouteFill,
  RiCheckLine,
  RiFileCopyLine,
  RiTerminalBoxFill
} from 'react-icons/ri';
import { apiService, API_BASE } from '../services/apiService';

const TOPICS = [
  'cctv-events',
  'gps-events',
  'weather-events',
  'audio-events',
  'sensor-events',
  'fused-events'
];

const BackendPipelineInternals = ({ streamMetrics, cctvAnalysis, onOpenYoloInspector }) => {
  const [activeSubTab, setActiveSubTab] = useState('kafka');
  const [selectedTopic, setSelectedTopic] = useState('fused-events');
  const [copied, setCopied] = useState(false);
  const [livePayload, setLivePayload] = useState(null);
  const [fullMetrics, setFullMetrics] = useState(null);
  const [cctvVideos, setCctvVideos] = useState([]);
  const [activeVideoName, setActiveVideoName] = useState(cctvAnalysis?.video_file || 'RoadAccidents001_x264.mp4');
  const [localCctv, setLocalCctv] = useState(cctvAnalysis || null);
  const [switchingVideo, setSwitchingVideo] = useState(false);
  const [videoTimestamp, setVideoTimestamp] = useState(Date.now());

  useEffect(() => {
    if (cctvAnalysis) {
      setLocalCctv(cctvAnalysis);
      if (cctvAnalysis.video_file) {
        setActiveVideoName(cctvAnalysis.video_file);
      }
      setVideoTimestamp(Date.now());
    }
  }, [cctvAnalysis]);

  useEffect(() => {
    apiService.getCctvVideos()
      .then(data => {
        if (data?.status === 'success' && data.data) {
          setCctvVideos(data.data);
          if (data.current_video) setActiveVideoName(data.current_video);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    let isMounted = true;
    const poll = () => {
      apiService.getKafkaPayload(selectedTopic).then(data => {
        if (isMounted && data) setLivePayload(data);
      });
      apiService.getFullStreamStatus().then(data => {
        if (isMounted && data) setFullMetrics(data);
      });
    };
    poll();
    const timer = setInterval(poll, 2500);
    return () => {
      isMounted = false;
      clearInterval(timer);
    };
  }, [selectedTopic, activeSubTab]);

  const handleSwitchCctv = async (videoName) => {
    setSwitchingVideo(true);
    try {
      const data = await apiService.switchCctvVideo(videoName);
      if (data?.status === 'success') {
        setActiveVideoName(data.video_name);
        setLocalCctv(data.analysis);
        setVideoTimestamp(Date.now());
      }
    } finally {
      setSwitchingVideo(false);
    }
  };

  const m = fullMetrics?.metrics || streamMetrics || {};
  const kb = fullMetrics?.kafka_bridge || {};
  const kafkaOn = Boolean(m.kafka_connected || kb.connected);
  const sparkOn = Boolean(m.spark_connected);

  const handleCopy = () => {
    navigator.clipboard.writeText(JSON.stringify(livePayload || {}, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="flex-1 flex flex-col arch-panel rounded-none border border-[#c8c5b8] bg-[#fcfbf9] overflow-hidden">
      {/* Developer Header Banner */}
      <div className="p-4 border-b border-[#dad7cb] bg-[#f4f3ee] flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="arch-header-badge">DEV</span>
            <h1 className="text-sm font-bold font-mono uppercase tracking-wider text-[#14171a]">
              BACKEND SYSTEM INTERNALS & LIVE KAFKA / SPARK TELEMETRY
            </h1>
          </div>
          <p className="text-xs font-mono text-[#5c6370] mt-0.5">
            Active transport: <strong className="text-[#14171a]">{m.stream_mode || 'local_recorded_video_replay'}</strong> · Bootstrap: {kb.bootstrap_servers || 'localhost:9092'}
          </p>
        </div>

        {/* Live Cluster Stats */}
        <div className="flex items-center gap-3 font-mono text-xs">
          <div className="bg-white border border-[#d2cfc3] px-2.5 py-1 rounded">
            <div className="text-[9px] text-[#666d7a] uppercase">APACHE KAFKA</div>
            <div className={`text-xs font-bold ${kafkaOn ? 'text-[#15803d]' : 'text-[#d97706]'}`}>
              {kafkaOn ? `CONNECTED (${m.kafka_published || kb.messages_published || 0} pub)` : 'OFFLINE'}
            </div>
          </div>
          <div className="bg-white border border-[#d2cfc3] px-2.5 py-1 rounded">
            <div className="text-[9px] text-[#666d7a] uppercase">SPARK STREAMING</div>
            <div className={`text-xs font-bold ${sparkOn ? 'text-[#15803d]' : 'text-[#d97706]'}`}>
              {sparkOn ? `ACTIVE (${m.spark_fused_count || 0} fused)` : (m.spark_enabled ? 'WAITING FOR JOIN' : 'STANDBY')}
            </div>
          </div>
          <div className="bg-white border border-[#d2cfc3] px-2.5 py-1 rounded">
            <div className="text-[9px] text-[#666d7a] uppercase">TICK LOOP</div>
            <div className="text-xs font-bold text-[#8b5cf6]">{m.ml_latency_ms || 0}ms / frame</div>
          </div>
        </div>
      </div>

      {/* Internal Sub-Tabs */}
      <div className="px-4 py-2 border-b border-[#dad7cb] bg-[#e5e2d6] flex items-center gap-2 overflow-x-auto text-xs font-mono">
        {[
          { id: 'kafka', label: '1. KAFKA BROKER & LIVE OFFSETS' },
          { id: 'spark', label: '2. SPARK STRUCTURED STREAMING' },
          { id: 'ml', label: '3. 4x ML MODELS (ACTUAL METRICS)' },
          { id: 'dijkstra', label: '4. DECISION ENGINE & OSM GRAPH' },
          { id: 'inspector', label: '5. LIVE KAFKA PAYLOAD INSPECTOR' },
          { id: 'cctv', label: '6. CCTV VIDEO SWITCHER' }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveSubTab(tab.id)}
            className={`px-3 py-1 rounded font-bold transition-all ${
              activeSubTab === tab.id
                ? 'bg-[#14171a] text-white shadow-sm'
                : 'bg-[#f0eee6] text-[#5c6370] hover:text-[#14171a] border border-[#c8c5b8]'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Main SubTab Content Area */}
      <div className="flex-1 p-4 overflow-y-auto font-mono text-xs space-y-4">
        {/* SUBTAB 1: KAFKA BROKER & TOPICS */}
        {activeSubTab === 'kafka' && (
          <div className="space-y-4">
            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <h3 className="text-xs font-bold uppercase text-[#14171a] mb-2 flex items-center gap-2">
                <RiDatabase2Fill className="text-[#0284c7]" size={15} />
                <span>Real Apache Kafka KRaft Broker Topic Telemetry</span>
              </h3>
              <p className="text-[11px] text-[#5c6370] font-sans mb-3">
                Single-node Apache Kafka 4.1.2 KRaft broker running natively on Java 24 at {kb.bootstrap_servers || 'localhost:9092'}. Each topic uses <strong>1 partition (Partition 0)</strong>; <strong>Latest Offset</strong> increments live per message across both `KafkaProducer` and Spark&apos;s `fused-events` consumer.
              </p>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse border border-[#e5e2d6] text-[11px]">
                  <thead>
                    <tr className="bg-[#f4f3ee] text-[#14171a] border-b border-[#e5e2d6]">
                      <th className="p-2 border-r border-[#e5e2d6]">Topic Name</th>
                      <th className="p-2 border-r border-[#e5e2d6]">Actual Source</th>
                      <th className="p-2 border-r border-[#e5e2d6]">Partition</th>
                      <th className="p-2 border-r border-[#e5e2d6]">Latest Offset</th>
                      <th className="p-2">Format</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#eceae0]">
                    {[
                      { topic: 'cctv-events', src: 'YOLOv8 on recorded MP4 frames' },
                      { topic: 'weather-events', src: 'Open-Meteo live Delhi forecast API' },
                      { topic: 'sensor-events', src: 'Corridor rolling speed telemetry (simulated)' },
                      { topic: 'audio-events', src: 'Acoustic dB/siren envelope (simulated)' },
                      { topic: 'gps-events', src: '5-unit Delhi ambulance fleet (simulated)' },
                      { topic: 'fused-events', src: 'Apache Spark 4.3 watermarked 4-stream join sink' },
                    ].map(row => {
                      const off = kb.topic_offsets?.[row.topic];
                      return (
                        <tr key={row.topic}>
                          <td className="p-2 font-bold text-[#0284c7] border-r border-[#e5e2d6]">{row.topic}</td>
                          <td className="p-2 border-r border-[#e5e2d6]">{row.src}</td>
                          <td className="p-2 border-r border-[#e5e2d6]">{off ? off.partition : (kafkaOn ? 0 : '—')}</td>
                          <td className="p-2 font-bold text-[#15803d] border-r border-[#e5e2d6]">
                            {off ? off.offset : (kafkaOn ? 'subscribed' : 'offline')}
                          </td>
                          <td className="p-2">UTF-8 JSON</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <h4 className="text-xs font-bold text-[#14171a] mb-2 uppercase">
                Live Kafka Bridge Counters
              </h4>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
                <div className="p-2 rounded bg-[#f4f3ee] border border-[#e5e2d6]">
                  <span className="text-[#5c6370]">State:</span>
                  <div className={`font-bold ${kafkaOn ? 'text-[#15803d]' : 'text-[#d97706]'}`}>
                    {kafkaOn ? 'CONNECTED' : 'OFFLINE'}
                  </div>
                </div>
                <div className="p-2 rounded bg-[#f4f3ee] border border-[#e5e2d6]">
                  <span className="text-[#5c6370]">Published Messages:</span>
                  <div className="font-bold text-[#14171a]">{m.kafka_published ?? kb.messages_published ?? 0}</div>
                </div>
                <div className="p-2 rounded bg-[#f4f3ee] border border-[#e5e2d6]">
                  <span className="text-[#5c6370]">Consumed Records:</span>
                  <div className="font-bold text-[#14171a]">{m.kafka_consumed ?? kb.messages_consumed ?? 0}</div>
                </div>
                <div className="p-2 rounded bg-[#f4f3ee] border border-[#e5e2d6]">
                  <span className="text-[#5c6370]">Spark Fused Consumed:</span>
                  <div className="font-bold text-[#8b5cf6]">{m.spark_fused_count ?? 0}</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* SUBTAB 2: SPARK STRUCTURED STREAMING */}
        {activeSubTab === 'spark' && (
          <div className="space-y-4">
            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <h3 className="text-xs font-bold uppercase text-[#14171a] mb-2 flex items-center gap-2">
                <RiCpuFill className="text-[#15803d]" size={15} />
                <span>PySpark 4.3.0 Structured Streaming 4-Stream Spatial-Temporal Join</span>
              </h3>
              <p className="text-[11px] text-[#5c6370] font-sans mb-3">
                Executes `spark/streaming_feature_join.py` with Java 24 + `citypulse-winfs.jar` and `spark-sql-kafka-0-10_2.13:4.3.0`, joining `cctv-events`, `weather-events`, `sensor-events`, and `audio-events` every 3 seconds into `fused-events`.
              </p>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div className="p-2.5 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="text-[10px] font-bold text-[#0284c7] mb-1">STAGE 1: KAFKA STREAM INGEST + WATERMARK</div>
                  <p className="text-[11px] font-sans text-[#5c6370]">
                    Parses UTF-8 JSON schemas from 4 Kafka topics and applies a 2-minute event-time watermark.
                  </p>
                  <code className="block mt-2 p-1.5 bg-[#f4f3ee] text-[9px] rounded text-[#333]">
                    .withWatermark("event_ts", "2 minutes")
                  </code>
                </div>

                <div className="p-2.5 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="text-[10px] font-bold text-[#15803d] mb-1">STAGE 2: TEMPORAL + SPATIAL INNER JOIN</div>
                  <p className="text-[11px] font-sans text-[#5c6370]">
                    Aligns CCTV & Weather within ±30s and ±0.02° bbox, then joins Sensor & Audio streams cleanly without stalling.
                  </p>
                  <code className="block mt-2 p-1.5 bg-[#f4f3ee] text-[9px] rounded text-[#333]">
                    abs(cctv.lat - weather.lat) &lt;= 0.02
                  </code>
                </div>

                <div className="p-2.5 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="text-[10px] font-bold text-[#8b5cf6] mb-1">STAGE 3: VECTORASSEMBLER -&gt; KAFKA SINK</div>
                  <p className="text-[11px] font-sans text-[#5c6370]">
                    Assembles 8-feature MLlib vectors and writes fused JSON records back to Kafka topic `fused-events`.
                  </p>
                  <code className="block mt-2 p-1.5 bg-[#f4f3ee] text-[9px] rounded text-[#333]">
                    .format("kafka").option("topic", "fused-events")
                  </code>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-[#eceae0] flex flex-wrap items-center justify-between gap-3 text-[11px]">
                <span>Spark Sink Status: <strong className={sparkOn ? 'text-[#15803d]' : 'text-[#d97706]'}>{sparkOn ? `CONNECTED (${m.spark_fused_count} fused records)` : 'NOT ACTIVE YET'}</strong></span>
                <span>Kafka Broker: <strong className={kafkaOn ? 'text-[#15803d]' : 'text-[#d97706]'}>{kafkaOn ? 'CONNECTED' : 'OFFLINE'}</strong></span>
                <span>Last Decision Source: <strong className="text-[#0284c7]">{m.last_event_source || 'none yet'}</strong></span>
              </div>
            </div>
          </div>
        )}

        {/* SUBTAB 3: 4x ML MODELS (ACTUAL SAVED METRICS) */}
        {activeSubTab === 'ml' && (
          <div className="space-y-4">
            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <h3 className="text-xs font-bold uppercase text-[#14171a] mb-2 flex items-center gap-2">
                <RiBrainFill className="text-[#8b5cf6]" size={15} />
                <span>Four Saved Machine Learning Artifacts & Verified Evaluation Metrics</span>
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-[#14171a] text-xs">Model 1: Random Forest (`random_forest_incident_v1.pkl`)</span>
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#0284c7] text-white font-bold">BINARY (SEV ≥ 3)</span>
                  </div>
                  <p className="text-[11px] font-sans text-[#5c6370] mb-2">
                    Trained on 200k sampled US Accidents records predicting high-severity (`Severity ≥ 3`) vs routine severity.
                  </p>
                  <div className="text-[10px] text-[#14171a] bg-[#f4f3ee] p-1.5 rounded">
                    Stored Metadata: <strong>65.0% Accuracy</strong> · <strong>0.713 ROC-AUC</strong>
                  </div>
                </div>

                <div className="p-3 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-[#14171a] text-xs">Model 2: XGBoost SMOTE (`xgboost_severity_v2_smote.pkl`)</span>
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#c92a2a] text-white font-bold">4-CLASS</span>
                  </div>
                  <p className="text-[11px] font-sans text-[#5c6370] mb-2">
                    Classifies severity Levels 1–4 across weather & road features after SMOTE training oversampling.
                  </p>
                  <div className="text-[10px] text-[#14171a] bg-[#f4f3ee] p-1.5 rounded">
                    Stored Metadata: <strong>64.7% Accuracy</strong> · <strong>0.331 Macro-F1</strong>
                  </div>
                </div>

                <div className="p-3 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-[#14171a] text-xs">Model 3: PyTorch LSTM (`lstm_traffic_v1.pt`)</span>
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#15803d] text-white font-bold">TIME-SERIES</span>
                  </div>
                  <p className="text-[11px] font-sans text-[#5c6370] mb-2">
                    2-layer LSTM ingesting 5-step rolling corridor speed windows to forecast speed 15 minutes ahead (trained on synthetic waves).
                  </p>
                  <div className="text-[10px] text-[#14171a] bg-[#f4f3ee] p-1.5 rounded">
                    Stored Metadata: <strong>3.66 km/h MAE</strong> · <strong>5.77 km/h RMSE</strong>
                  </div>
                </div>

                <div className="p-3 rounded bg-[#fcfbf9] border border-[#d6d3c7]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-[#14171a] text-xs">Model 4: TF-IDF NLP (`nlp_classifier_v1.pkl`)</span>
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-[#f59e0b] text-white font-bold">TF-IDF</span>
                  </div>
                  <p className="text-[11px] font-sans text-[#5c6370] mb-2">
                    Evaluates typed Citizen SOS text with out-of-vocabulary protection (`matched_tokens == 0` guard).
                  </p>
                  <div className="text-[10px] text-[#14171a] bg-[#f4f3ee] p-1.5 rounded">
                    Vocabulary: <strong>5,000 n-grams</strong> (synthetic negative training baseline)
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* SUBTAB 4: DECISION ENGINE & DIJKSTRA */}
        {activeSubTab === 'dijkstra' && (
          <div className="space-y-4">
            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <h3 className="text-xs font-bold uppercase text-[#14171a] mb-2 flex items-center gap-2">
                <RiRouteFill className="text-[#0284c7]" size={15} />
                <span>Decision Engine: OSM MultiDiGraph Dijkstra + Localized Incident Penalties</span>
              </h3>
              <p className="text-[11px] text-[#5c6370] font-sans mb-3">
                Computes ambulance shortest-time paths and civilian bypass diversions over Central Delhi OpenStreetMap data (`data/delhi_osm_graph.graphml`: 6,792 nodes, 16,650 edges).
              </p>

              <div className="p-3 bg-[#f4f3ee] border border-[#e5e2d6] rounded font-mono text-[11px] text-[#14171a] space-y-2">
                <div className="font-bold text-[#0284c7]">Dynamic Edge Cost Formulation:</div>
                <div className="p-2 bg-white rounded border border-[#d2cfc3] text-xs font-bold">
                  Weight(u, v) = [ EdgeLength_m / LocalSpeed_m_s ] × RainFriction × LocalizedIncidentPenalty
                </div>
                <ul className="list-disc list-inside text-[#5c6370] font-sans text-[11px] space-y-1">
                  <li><strong>MultiDiGraph Handling:</strong> Resolves minimum-weight parallel edges via `_best_edge_attrs(u, v)` for accurate road distances & ETAs.</li>
                  <li><strong>Localized Congestion:</strong> Edges within 550m of active incidents use LSTM forecast speeds & proximity penalties; diversion mode adds a 35x block penalty to compute real detours.</li>
                </ul>
              </div>
            </div>
          </div>
        )}

        {/* SUBTAB 5: LIVE KAFKA PAYLOAD INSPECTOR */}
        {activeSubTab === 'inspector' && (
          <div className="space-y-3">
            <div className="arch-panel p-3 border border-[#d6d3c7] bg-white rounded">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <RiTerminalBoxFill className="text-[#14171a]" size={16} />
                  <span className="text-xs font-bold uppercase text-[#14171a]">Live Kafka Event Payload Inspector</span>
                </div>

                <div className="flex items-center gap-1 overflow-x-auto text-[10px] font-mono">
                  {TOPICS.map(topic => (
                    <button
                      key={topic}
                      onClick={() => setSelectedTopic(topic)}
                      className={`px-2 py-0.5 rounded border transition-all ${
                        selectedTopic === topic
                          ? 'bg-[#14171a] text-white border-[#14171a]'
                          : 'bg-[#f7f6f2] text-[#5c6370] border-[#d2cfc3] hover:bg-[#eae8df]'
                      }`}
                    >
                      {topic}
                    </button>
                  ))}
                </div>
              </div>

              <div className="relative rounded bg-[#14171a] text-[#e2e8f0] p-3 font-mono text-[11px] overflow-x-auto border border-[#333842]">
                <div className="flex items-center justify-between mb-2 pb-2 border-b border-[#333842] text-[#8e94a0] text-[10px]">
                  <span>
                    TOPIC: <strong className="text-cyan-400">{selectedTopic}</strong>{' '}
                    {livePayload?.kafka_connected
                      ? <span className="text-emerald-400 font-bold">[LIVE APACHE KAFKA · P:{livePayload.partition} OFF:{livePayload.offset}]</span>
                      : <span className="text-amber-400 font-bold">[LOCAL REPLAY / BROKER OFF]</span>}
                  </span>
                  <button
                    onClick={handleCopy}
                    className="flex items-center gap-1 text-[10px] text-white bg-[#333842] hover:bg-[#444b58] px-2 py-0.5 rounded transition-all"
                  >
                    {copied ? <RiCheckLine className="text-emerald-400" /> : <RiFileCopyLine />}
                    <span>{copied ? 'Copied' : 'Copy JSON'}</span>
                  </button>
                </div>

                <pre className="text-emerald-300">
                  {JSON.stringify(livePayload || {}, null, 2)}
                </pre>
              </div>
            </div>
          </div>
        )}

        {/* SUBTAB 6: CCTV QUICK SWITCHER (LINKS TO FULL TAB 04) */}
        {activeSubTab === 'cctv' && (
          <div className="space-y-4">
            <div className="arch-panel p-4 border border-[#d6d3c7] bg-white rounded">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div>
                  <h3 className="text-xs font-bold uppercase text-[#14171a] flex items-center gap-2">
                    <RiCpuFill className="text-[#c92a2a]" size={16} />
                    <span>Quick CCTV Video Switcher</span>
                  </h3>
                  <p className="text-[11px] text-[#5c6370] font-sans mt-0.5">
                    For frame-by-frame stepping, raw vs. overlay comparison, bounding-box table, and pairwise IoU equations, open Tab 04.
                  </p>
                </div>
                <button
                  onClick={() => onOpenYoloInspector && onOpenYoloInspector()}
                  className="px-3 py-1.5 bg-[#c92a2a] hover:bg-[#b02525] text-white text-xs font-bold rounded shadow-sm"
                >
                  OPEN FULL VIDEO AI &amp; YOLO INSPECTOR ➔
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
                <div className="p-3 bg-red-50/50 border border-red-200 rounded">
                  <div className="text-[11px] font-bold text-red-800 uppercase mb-2">Accident Videos</div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {cctvVideos.filter(v => v.category === 'Accident').slice(0, 6).map(v => (
                      <button
                        key={v.id}
                        disabled={switchingVideo}
                        onClick={() => handleSwitchCctv(v.name)}
                        className={`text-left p-2 rounded text-[11px] font-mono border ${
                          activeVideoName === v.name ? 'bg-red-600 text-white border-red-700 font-bold' : 'bg-white text-gray-800 border-red-200'
                        }`}
                      >
                        <div className="truncate">{v.name}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-3 bg-emerald-50/50 border border-emerald-200 rounded">
                  <div className="text-[11px] font-bold text-emerald-800 uppercase mb-2">Normal Traffic Videos</div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {cctvVideos.filter(v => v.category === 'Normal Traffic').slice(0, 6).map(v => (
                      <button
                        key={v.id}
                        disabled={switchingVideo}
                        onClick={() => handleSwitchCctv(v.name)}
                        className={`text-left p-2 rounded text-[11px] font-mono border ${
                          activeVideoName === v.name ? 'bg-emerald-600 text-white border-emerald-700 font-bold' : 'bg-white text-gray-800 border-emerald-200'
                        }`}
                      >
                        <div className="truncate">{v.name}</div>
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
                <div className="lg:col-span-7 bg-[#14171a] p-2 border border-gray-700 rounded">
                  <img
                    src={`${API_BASE}/api/cctv/frame?t=${videoTimestamp}`}
                    alt="Live YOLO Detection Frame"
                    className="w-full aspect-video object-contain bg-black"
                  />
                </div>
                <div className="lg:col-span-5 space-y-2 text-xs">
                  <div>Active File: <strong>{activeVideoName}</strong></div>
                  <div>Frame: <strong>{localCctv?.frame_num ?? 0}</strong></div>
                  <div>Vehicles: <strong>{localCctv?.vehicles_detected ?? 0}</strong></div>
                  <div>Anomaly Score: <strong className="text-[#c92a2a]">{localCctv?.anomaly_score ?? 0.15}</strong></div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default BackendPipelineInternals;
