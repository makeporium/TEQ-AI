import React from 'react';
import { 
  RiVideoFill, 
  RiCompass3Fill, 
  RiRainyFill, 
  RiRoadMapFill, 
  RiVolumeUpFill, 
  RiDatabase2Fill 
} from 'react-icons/ri';

const StreamCard = ({ num, title, icon: Icon, metric, barColor, status = 'REPLAY' }) => {
  return (
    <div className="bg-[#fcfbf9] border border-[#d6d3c7] p-2.5 rounded flex flex-col justify-between hover:border-[#14171a] transition-all">
      {/* Top title & icon */}
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold text-[#14171a]">
          <Icon size={13} className="text-[#5c6370]" />
          <span>{num}. {title}</span>
        </div>
        <span className={`text-[8px] font-mono px-1 py-0.2 rounded text-white font-bold uppercase ${status === 'LIVE' ? 'bg-[#15803d]' : status === 'SIMULATED' ? 'bg-[#d97706]' : 'bg-[#0284c7]'}`}>
          {status}
        </span>
      </div>

      {/* Dynamic Waveform Graphic */}
      <div className="h-7 my-1.5 flex items-end justify-between gap-0.5 px-1 bg-[#f4f3ee] rounded border border-[#e5e2d6] overflow-hidden">
        {[
          'animate-wave-1', 'animate-wave-3', 'animate-wave-2', 'animate-wave-5', 
          'animate-wave-4', 'animate-wave-1', 'animate-wave-2', 'animate-wave-3',
          'animate-wave-5', 'animate-wave-4', 'animate-wave-2', 'animate-wave-1'
        ].map((animClass, i) => (
          <div 
            key={i} 
            className={`w-1 rounded-t transition-all ${barColor} ${animClass}`} 
            style={{ height: `${25 + (i * 17) % 65}%` }}
          />
        ))}
      </div>

      {/* Metric footer */}
      <div className="text-[10px] font-mono font-semibold text-[#14171a] truncate">
        {metric}
      </div>
    </div>
  );
};

const CityPulseStreams = ({ streamMetrics }) => {
  const m = streamMetrics || {};

  return (
    <div className="arch-panel rounded-none border border-[#c8c5b8] bg-[#fcfbf9] p-3">
      {/* Header */}
      <div className="flex items-center justify-between mb-2.5 pb-2 border-b border-[#dad7cb]">
        <div className="flex items-center gap-2">
          <span className="arch-header-badge">04</span>
          <div>
            <h2 className="text-xs font-bold font-mono uppercase tracking-wider text-[#14171a]">
              THE TEQ PULSE
            </h2>
            <span className="text-[10px] font-mono text-[#5c6370]">
              CURRENT INPUT STATUS. {m.ml_latency_ms ? `[LOCAL LOOP: ${m.ml_latency_ms}ms]` : ''}
            </span>
          </div>
        </div>
      </div>

      {/* 6 Stream Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
        <StreamCard
          num="1"
          title="CCTV (VIDEO)"
          icon={RiVideoFill}
          metric={m.cctv_fps ? `${m.cctv_fps.toLocaleString()} frames/s · recorded replay` : "Waiting for camera frame"}
          barColor="bg-[#0284c7]"
          status="REPLAY"
        />

        <StreamCard
          num="2"
          title="GPS (AMBULANCES)"
          icon={RiCompass3Fill}
          metric={m.ambulances_active ? `${m.ambulances_active} simulated units` : "Fleet not loaded"}
          barColor="bg-[#0ea5e9]"
          status="SIMULATED"
        />

        <StreamCard
          num="3"
          title="WEATHER"
          icon={RiRainyFill}
          metric={m.weather_temp_c ? `${m.weather_temp_c}°C · Open-Meteo` : "Waiting for weather"}
          barColor="bg-[#10b981]"
          status="LIVE"
        />

        <StreamCard
          num="4"
          title="ROAD SENSORS"
          icon={RiRoadMapFill}
          metric="No sensor source connected"
          barColor="bg-[#f59e0b]"
          status="PLANNED"
        />

        <StreamCard
          num="5"
          title="AUDIO (SIRENS)"
          icon={RiVolumeUpFill}
          metric="No audio source connected"
          barColor="bg-[#ef4444]"
          status="PLANNED"
        />

        <StreamCard
          num="6"
          title="ACCIDENT STREAM"
          icon={RiDatabase2Fill}
          metric={m.events_processed ? `${m.events_processed.toLocaleString()} local loop ticks` : "Waiting for replay"}
          barColor="bg-[#8b5cf6]"
          status="REPLAY"
        />
      </div>
    </div>
  );
};

export default CityPulseStreams;
