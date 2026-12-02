import React from 'react';
import { RiBuilding4Line } from 'react-icons/ri';

const Header = ({
  activeTab,
  setActiveTab,
  currentTime,
  backendStatus = 'disconnected',
  onOpenCitizenSos,
  incidents = [],
  events = [],
  streamMetrics = null,
  demoState = null,
  onDemoControl = null
}) => {
  const m = streamMetrics || {};
  const tickerItems = incidents.length > 0
    ? incidents.slice(0, 6).map(inc => ({
        time: inc.timestamp || 'Live',
        text: `${inc.severity_label || inc.type} — ${inc.road} (${inc.source || 'replay'})`
      }))
    : events.slice(0, 6).map(e => ({
        time: e.time || 'Live',
        text: `${e.title}: ${e.desc}`
      }));

  return (
    <header className="border-b border-[#c8c5b8] bg-[#ece9df] select-none shrink-0">
      {/* Top Masthead Bar */}
      <div className="px-5 py-2.5 flex flex-wrap items-center justify-between gap-4 border-b border-[#dad7cb]">
        {/* Left Branding */}
        <div className="flex items-center gap-4">
          <div className="flex items-baseline gap-2">
            <h1
              className="text-3xl lg:text-4xl font-extrabold tracking-tight text-[#14171a] uppercase leading-none"
              style={{ fontFamily: "'Bebas Neue', 'Oswald', sans-serif" }}
            >
              TEQ
            </h1>
            <span className="text-xs font-mono font-bold px-1.5 py-0.5 rounded bg-[#14171a] text-white">
              AI
            </span>
          </div>

          <div className="hidden sm:block border-l border-[#b5b1a3] pl-3">
            <span
              className="block text-[12px] font-bold tracking-wider text-[#14171a] uppercase"
              style={{ fontFamily: "'Oswald', sans-serif" }}
            >
              THAT ESCALATED QUICKLY
            </span>
            <span className="block text-[9px] font-mono text-[#5c6370] uppercase tracking-wider">
              AUTONOMOUS INCIDENT RESPONSE
            </span>
          </div>

          <div className="hidden xl:block border-l border-[#b5b1a3] pl-4">
            <div className="text-[11px] font-mono text-[#14171a] font-bold tracking-wide">
              SEE IT. UNDERSTAND IT. RESPOND BEFORE IT SPREADS.
            </div>
            <div className="text-[10px] font-mono text-[#666d7a] flex items-center gap-1.5">
              <span>MULTIMODAL SENSING</span>
              <span>➔</span>
              <span>KAFKA + SPARK FUSION</span>
              <span>➔</span>
              <span>DIJKSTRA ROUTING</span>
              <span>➔</span>
              <span className="text-[#c92a2a] font-bold">SUB-SECOND DISPATCH</span>
            </div>
          </div>
        </div>

        {/* Center / Right Metadata Telemetry */}
        <div className="flex items-center gap-3 lg:gap-4 flex-wrap">
          {/* Clock */}
          <div className="bg-[#f7f6f2] border border-[#d2cfc3] px-3 py-1 rounded text-right">
            <div className="text-[9px] font-mono text-[#666d7a] uppercase font-semibold">
              LIVE SYSTEM CLOCK
            </div>
            <div className="text-sm font-mono font-bold text-[#14171a] tracking-tight">
              {currentTime} <span className="text-[10px] text-[#666d7a]">IST</span>
            </div>
          </div>

          {/* System Status Banner */}
          <div className="bg-[#f7f6f2] border border-[#d2cfc3] px-3 py-1 rounded">
            {backendStatus === 'connected' ? (
              <>
                <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold text-[#15803d]">
                  <span className="w-2 h-2 rounded-full bg-[#15803d] animate-pulse" />
                  <span>BACKEND: LIVE (FASTAPI + WS)</span>
                </div>
                <div className="text-[9px] font-mono text-[#5c6370] flex items-center gap-1.5">
                  <span className={m.kafka_connected ? 'text-[#15803d] font-bold' : 'text-[#d97706]'}>
                    Kafka: {m.kafka_connected ? 'LIVE' : 'OFF'}
                  </span>
                  <span>·</span>
                  <span className={m.spark_connected ? 'text-[#15803d] font-bold' : 'text-[#d97706]'}>
                    Spark: {m.spark_connected ? `STREAM (${m.spark_fused_count || 0})` : (m.spark_enabled ? 'WAITING' : 'OFF')}
                  </span>
                </div>
              </>
            ) : (
              <>
                <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold text-[#d97706]">
                  <span className="w-2 h-2 rounded-full bg-[#d97706]" />
                  <span>BACKEND: {backendStatus.toUpperCase()} (FALLBACK)</span>
                </div>
                <div className="text-[9px] font-mono text-[#5c6370]">
                  LAUNCH: START_SYSTEM.bat
                </div>
              </>
            )}
          </div>

          {/* City Selector */}
          <div className="bg-[#f7f6f2] border border-[#d2cfc3] px-3 py-1 rounded flex items-center gap-2">
            <RiBuilding4Line className="text-[#14171a]" size={16} />
            <div>
              <div className="text-[9px] font-mono text-[#666d7a] uppercase">CITY</div>
              <div className="text-xs font-bold font-mono text-[#14171a] flex items-center gap-1">
                <span>New Delhi</span>
                <span className="text-[9px] text-[#5c6370] font-normal">| 6,792 OSM NODES · LIVE TRAFFIC v2</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Tabs Bar */}
      <div className="px-5 py-1.5 flex flex-wrap items-center justify-between gap-2 bg-[#e5e2d6] border-b border-[#dad7cb]">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setActiveTab('live')}
            className={`px-3 py-1 rounded text-xs font-mono font-bold flex items-center gap-2 transition-all ${
              activeTab === 'live'
                ? 'bg-[#14171a] text-white shadow-sm'
                : 'bg-[#f0eee6] text-[#4a505c] hover:text-[#14171a] hover:bg-[#faf9f5] border border-[#c8c5b8]'
            }`}
          >
            <span className="text-[10px] opacity-75">01</span>
            <span>CITY OPERATIONS MAP</span>
          </button>

          <button
            onClick={() => setActiveTab('pipeline')}
            className={`px-3 py-1 rounded text-xs font-mono font-bold flex items-center gap-2 transition-all ${
              activeTab === 'pipeline'
                ? 'bg-[#14171a] text-white shadow-sm'
                : 'bg-[#f0eee6] text-[#4a505c] hover:text-[#14171a] hover:bg-[#faf9f5] border border-[#c8c5b8]'
            }`}
          >
            <span className="text-[10px] opacity-75">02</span>
            <span>KAFKA & SPARK PIPELINE</span>
            <span className={`text-[9px] px-1.5 py-0.2 rounded text-white uppercase font-bold ${
              m.kafka_connected && m.spark_connected ? 'bg-[#15803d]' : 'bg-[#0284c7]'
            }`}>
              {m.kafka_connected && m.spark_connected ? 'LIVE' : 'INTERNALS'}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('intersection')}
            className={`px-3 py-1 rounded text-xs font-mono font-bold flex items-center gap-2 transition-all ${
              activeTab === 'intersection'
                ? 'bg-[#14171a] text-white shadow-sm'
                : 'bg-[#f0eee6] text-[#4a505c] hover:text-[#14171a] hover:bg-[#faf9f5] border border-[#c8c5b8]'
            }`}
          >
            <span className="text-[10px] opacity-75">03</span>
            <span>INTERSECTION SIGNALS AI</span>
          </button>

          <button
            onClick={() => setActiveTab('yolo')}
            className={`px-3 py-1 rounded text-xs font-mono font-bold flex items-center gap-2 transition-all ${
              activeTab === 'yolo'
                ? 'bg-[#c92a2a] text-white shadow-sm'
                : 'bg-[#f0eee6] text-[#c92a2a] hover:bg-[#faf9f5] border border-[#fca5a5]'
            }`}
          >
            <span className="text-[10px] opacity-75">04</span>
            <span>VIDEO AI & YOLO INSPECTOR</span>
          </button>
        </div>

        <div className="flex items-center gap-3 text-xs font-mono">
          <button
            onClick={onOpenCitizenSos}
            className="px-3 py-1 bg-[#c92a2a] hover:bg-[#b02525] active:scale-95 text-white font-bold rounded flex items-center gap-1.5 shadow transition-all"
            title="Inject real-time bystander emergency text and run live NLP inference"
          >
            <span className="w-2 h-2 rounded-full bg-white animate-pulse" />
            <span>REPORT CITIZEN SOS</span>
          </button>
          <div className="hidden lg:flex items-center gap-2 text-[#4a505c]">
            <span className="w-2 h-2 rounded-full bg-[#c92a2a] animate-ping" />
            <span className="font-bold text-[#c92a2a]">{incidents.length} ACTIVE MONITORED</span>
          </div>
        </div>
      </div>

      {/* Dynamic Live Incidents Ticker Strip */}
      <div className="bg-[#14171a] text-white px-5 py-1.5 flex items-center overflow-hidden text-xs font-mono">
        <div className="flex items-center gap-2 pr-4 border-r border-[#333842] shrink-0 text-[#ff4d4f] font-bold">
          <span className="w-2 h-2 rounded-full bg-[#ff4d4f] animate-pulse" />
          <span>LIVE FEED</span>
        </div>

        <div className="flex-1 overflow-x-auto whitespace-nowrap scrollbar-none px-4 flex items-center gap-4 text-[11px] text-[#cfd3dc]">
          {tickerItems.length === 0 ? (
            <span className="text-[#8e94a0]">
              Monitoring Central Delhi streams (CCTV replay + Open-Meteo weather + Kafka/Spark)... No flagged incidents yet.
            </span>
          ) : (
            tickerItems.map((item, idx) => (
              <React.Fragment key={idx}>
                {idx > 0 && <span className="text-[#555a66]">|</span>}
                <span className="hover:text-white transition-colors">
                  <strong className="text-white">{item.time}</strong> {item.text}
                </span>
              </React.Fragment>
            ))
          )}
        </div>

        <div className="hidden sm:flex items-center gap-1 pl-3 border-l border-[#333842] shrink-0 text-[10px] text-[#00e5ff] font-bold">
          <span>➔ {incidents.length} ACTIVE IN MEMORY</span>
        </div>
      </div>

      {/* Presentation & Demo Control Strip */}
      {onDemoControl && (
        <div className="bg-[#f4f3ee] border-t border-[#dad7cb] px-5 py-1 flex flex-wrap items-center justify-between gap-2 text-[10px] font-mono">
          <div className="flex items-center gap-2 text-[#4a505c]">
            <span className="font-bold text-[#14171a]">DEMO &amp; TIME CONTROLS:</span>
            <span>Sim Clock: <strong className="text-[#0284c7]">{demoState?.sim_time || currentTime}</strong></span>
            {demoState?.sim_clock_offset_minutes > 0 && (
              <span className="px-1.5 py-0.2 rounded bg-blue-100 text-blue-800 font-bold">
                +{demoState.sim_clock_offset_minutes}m ahead
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <button
              onClick={() => onDemoControl('advance_time', { minutes: 5 })}
              className="px-2 py-0.5 rounded bg-white hover:bg-blue-50 border border-[#c8c5b8] text-[#14171a] font-bold"
              title="Advance simulation clock by +5 min, step LSTM histories, signals, and ambulances"
            >
              ⏩ +5m TIME STEP
            </button>
            <button
              onClick={() => onDemoControl('trigger_crash')}
              className="px-2 py-0.5 rounded bg-[#c92a2a] hover:bg-[#b02525] text-white font-bold"
              title="Jump CCTV network to a real crash clip frame and trigger Kafka/Spark incident flow"
            >
              🚨 TRIGGER CRASH CLIP
            </button>
            <button
              onClick={() => onDemoControl('set_speed', { multiplier: demoState?.demo_speed_multiplier > 1 ? 1 : 3 })}
              className={`px-2 py-0.5 rounded border font-bold ${
                demoState?.demo_speed_multiplier > 1
                  ? 'bg-[#7c3aed] text-white border-[#6d28d9]'
                  : 'bg-white text-[#14171a] border-[#c8c5b8]'
              }`}
            >
              ⚡ SPEED: {demoState?.demo_speed_multiplier || 1}×
            </button>
            <button
              onClick={() => onDemoControl('toggle_auto_dispatch')}
              className={`px-2 py-0.5 rounded border font-bold ${
                demoState?.auto_dispatch_enabled
                  ? 'bg-[#15803d] text-white border-[#166534]'
                  : 'bg-amber-50 text-amber-900 border-amber-300'
              }`}
              title="Toggle between Human Approval vs Autonomous Ambulance Dispatch"
            >
              {demoState?.auto_dispatch_enabled ? '🤖 AUTO-DISPATCH: ON' : '👤 MODE: MANUAL REVIEW'}
            </button>
          </div>
        </div>
      )}
    </header>
  );
};

export default Header;
