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
  const badgeColor = status === 'LIVE' || status === 'KAFKA+SPARK'
    ? 'bg-[#15803d]'
    : status === 'SIMULATED'
      ? 'bg-[#d97706]'
      : status === 'KAFKA'
        ? 'bg-[#0284c7]'
        : 'bg-[#0284c7]';

  return (
    <div className="bg-[#fcfbf9] border border-[#d6d3c7] p-2.5 rounded flex flex-col justify-between hover:border-[#14171a] transition-all">
      <div className="flex items-center justify-between mb-1 gap-1">
        <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold text-[#14171a] truncate">
          <Icon size={13} className="text-[#5c6370] shrink-0" />
          <span className="truncate">{num}. {title}</span>
        </div>
        <span className={`text-[8px] font-mono px-1 py-0.2 rounded text-white font-bold uppercase shrink-0 ${badgeColor}`}>
          {status}
        </span>
      </div>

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

      <div className="text-[10px] font-mono font-semibold text-[#14171a] truncate">
        {metric}
      </div>
    </div>
  );
};

const CityPulseStreams = ({ streamMetrics, intersectionState }) => {
  const m = streamMetrics || {};
  const isBroker = Boolean(m.kafka_connected);
  const isSpark = Boolean(m.spark_connected);
  const lstmSpeed = intersectionState?.lstm_corridor_speed_kmh;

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
              {isSpark
                ? `KAFKA + SPARK FUSED (${m.spark_fused_count || 0} batches) · [LOOP ${m.ml_latency_ms || 0}ms]`
                : isBroker
                  ? `KAFKA BROKER CONNECTED (${m.kafka_published || 0} pub) · [LOOP ${m.ml_latency_ms || 0}ms]`
                  : `LOCAL REPLAY MODE · [LOOP ${m.ml_latency_ms || 0}ms]`}
            </span>
          </div>
        </div>
      </div>

      {/* 6 Stream Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
        <StreamCard
          num="1"
          title="CCTV (YOLO)"
          icon={RiVideoFill}
          metric={m.cctv_fps ? `${m.cctv_fps.toLocaleString()} FPS · recorded MP4` : "Waiting for frame"}
          barColor="bg-[#0284c7]"
          status={isBroker ? "KAFKA" : "REPLAY"}
        />

        <StreamCard
          num="2"
          title="GPS (FLEET)"
          icon={RiCompass3Fill}
          metric={m.ambulances_active ? `${m.ambulances_active} OSM units` : "Fleet idle"}
          barColor="bg-[#0ea5e9]"
          status="SIMULATED"
        />

        <StreamCard
          num="3"
          title="WEATHER"
          icon={RiRainyFill}
          metric={m.weather_temp_c !== null && m.weather_temp_c !== undefined ? `${m.weather_temp_c}°C · Open-Meteo` : "Waiting for weather"}
          barColor="bg-[#10b981]"
          status="LIVE"
        />

        <StreamCard
          num="4"
          title="ROAD CORRIDORS"
          icon={RiRoadMapFill}
          metric={lstmSpeed ? `LSTM ${lstmSpeed} km/h (sim stream)` : "Corridor sim active"}
          barColor="bg-[#f59e0b]"
          status="SIMULATED"
        />

        <StreamCard
          num="5"
          title="AUDIO TELEMETRY"
          icon={RiVolumeUpFill}
          metric={isBroker ? "Published on audio-events" : "Simulated acoustic signal"}
          barColor="bg-[#ef4444]"
          status="SIMULATED"
        />

        <StreamCard
          num="6"
          title="SPARK FUSION"
          icon={RiDatabase2Fill}
          metric={isSpark ? `${m.spark_fused_count || 0} joined vectors` : (m.events_processed ? `${m.events_processed} ticks` : "Waiting")}
          barColor="bg-[#8b5cf6]"
          status={isSpark ? "KAFKA+SPARK" : "REPLAY"}
        />
      </div>
    </div>
  );
};

export default CityPulseStreams;
