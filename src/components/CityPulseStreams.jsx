import React, { useEffect, useRef, useState } from 'react';
import {
  RiVideoFill,
  RiCompass3Fill,
  RiRainyFill,
  RiRoadMapFill,
  RiVolumeUpFill,
  RiVolumeMuteFill,
  RiDatabase2Fill,
  RiArrowRightLine
} from 'react-icons/ri';
import { playAcousticTelemetry } from '../utils/audioSynth';

const StreamCard = ({ num, title, topic, icon: Icon, primaryVal, roleDesc, status = 'REPLAY', accentBorder = 'border-[#d6d3c7]', extraAction = null }) => {
  const badgeColor = status === 'LIVE API' || status === 'KAFKA+SPARK'
    ? 'bg-[#15803d]'
    : status === 'SIMULATED'
      ? 'bg-[#d97706]'
      : 'bg-[#0284c7]';

  return (
    <div className={`bg-[#fcfbf9] border ${accentBorder} p-2.5 rounded flex flex-col justify-between gap-1.5 hover:border-[#14171a] transition-all`}>
      <div className="flex items-center justify-between gap-1">
        <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold text-[#14171a]">
          <Icon size={14} className="text-[#374151] shrink-0" />
          <span>{num}. {title}</span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          {extraAction}
          <span className={`text-[8px] font-mono px-1.5 py-0.5 rounded text-white font-bold uppercase shrink-0 ${badgeColor}`}>
            {status}
          </span>
        </div>
      </div>

      <div className="bg-[#f4f3ee] border border-[#e5e2d6] rounded px-2 py-1 text-[10px] font-mono font-bold text-[#14171a]">
        {primaryVal}
      </div>

      <div className="text-[9.5px] font-sans text-[#5c6370] leading-snug">
        <span className="font-mono text-[#0284c7] font-semibold">{topic}</span> · {roleDesc}
      </div>
    </div>
  );
};

const CityPulseStreams = ({ streamMetrics, intersectionState, cctvAnalysis, latestPayloads = {} }) => {
  const m = streamMetrics || {};
  const isBroker = Boolean(m.kafka_connected);
  const isSpark = Boolean(m.spark_connected);
  const lstmSpeed = intersectionState?.lstm_corridor_speed_kmh;
  const cctvP = latestPayloads['cctv-events'] || {};
  const weatherP = latestPayloads['weather-events'] || {};
  const sensorP = latestPayloads['sensor-events'] || {};
  const audioP = latestPayloads['audio-events'] || {};
  const fusedP = latestPayloads['fused-events'] || {};

  const [audioListening, setAudioListening] = useState(false);
  const lastAudioEventRef = useRef(null);

  useEffect(() => {
    if (!audioListening || !audioP?.event_id) return;
    if (lastAudioEventRef.current === audioP.event_id) return;
    lastAudioEventRef.current = audioP.event_id;
    playAcousticTelemetry(audioP.acoustic_signature || 'SIM_URBAN_FLOW', audioP.peak_db, audioP.peak_freq_hz);
  }, [audioListening, audioP?.event_id, audioP?.acoustic_signature, audioP?.peak_db, audioP?.peak_freq_hz]);

  return (
    <div className="arch-panel rounded-none border border-[#c8c5b8] bg-[#fcfbf9] p-3">
      {/* Header explaining WHY these 5 datasets + Spark exist */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5 pb-2 border-b border-[#dad7cb]">
        <div className="flex items-center gap-2">
          <span className="arch-header-badge">04</span>
          <div>
            <h2 className="text-xs font-bold font-mono uppercase tracking-wider text-[#14171a]">
              MULTI-MODAL DATASTREAMS → PYSPARK 4-WAY FEATURE FUSION
            </h2>
            <span className="text-[10px] font-sans text-[#5c6370]">
              Why 5 sources? Single sensors fail in isolation—Kafka streams 5 independent signals into Spark, which joins Streams 1+3+4+5 into an 8-feature vector (`fused-events`) before ML scoring.
            </span>
          </div>
        </div>
        <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-[#f4f3ee] border border-[#d6d3c7] text-[#14171a]">
          {isSpark
            ? `SPARK LIVE · ${m.spark_fused_count || 0} FUSED · LOOP ${m.ml_latency_ms || 0}ms`
            : isBroker
              ? `KAFKA LIVE (${m.kafka_published || 0} pub)`
              : `LOCAL REPLAY · ${m.ml_latency_ms || 0}ms`}
        </span>
      </div>

      {/* 5 Source Streams -> 1 Joined Spark Sink */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
        <StreamCard
          num="1"
          title="CCTV Vision (YOLO)"
          topic="cctv-events"
          icon={RiVideoFill}
          primaryVal={`${cctvAnalysis?.vehicles_detected ?? cctvP.vehicles_detected ?? 0} veh · IoU Anomaly ${cctvAnalysis?.anomaly_score ?? cctvP.anomaly_score ?? 0.15}`}
          roleDesc={`Counts vehicles & bounding-box overlap (${cctvAnalysis?.camera_id || 'CAM-DEL-IG-01'})`}
          status={isBroker ? "KAFKA REPLAY" : "REPLAY"}
        />

        <StreamCard
          num="2"
          title="Open-Meteo Weather"
          topic="weather-events"
          icon={RiRainyFill}
          primaryVal={m.weather_temp_c !== null && m.weather_temp_c !== undefined
            ? `${m.weather_temp_c}°C · Vis ${weatherP.visibility_mi ?? '—'} mi · Hum ${weatherP.humidity_pct ?? '—'}%`
            : "Fetching New Delhi weather"}
          roleDesc="Supplies road friction & RF/XGBoost weather context"
          status="LIVE API"
        />

        <StreamCard
          num="3"
          title="Corridor Speeds (LSTM)"
          topic="sensor-events"
          icon={RiRoadMapFill}
          primaryVal={`${sensorP.observed_speed_kmh ?? lstmSpeed ?? 35} km/h (Drop ${sensorP.speed_drop_pct ?? 0}%)`}
          roleDesc="Detects sudden bottleneck drops & drives 15m LSTM forecast"
          status="SIMULATED"
        />

        <StreamCard
          num="4"
          title="Acoustic / Siren Array"
          topic="audio-events"
          icon={RiVolumeUpFill}
          primaryVal={`${audioP.peak_db ?? 68.0} dB · ${audioP.acoustic_signature || 'SIM_URBAN_FLOW'}`}
          roleDesc="Synthesized telemetry (>90 dB crash / siren wail) — click Listen to hear Web Audio synth"
          status="SIMULATED"
          extraAction={(
            <button
              onClick={() => {
                const next = !audioListening;
                setAudioListening(next);
                if (next) {
                  playAcousticTelemetry(audioP.acoustic_signature || 'SIM_SIREN_WAIL', audioP.peak_db || 88, audioP.peak_freq_hz || 1180);
                }
              }}
              className={`text-[8px] font-mono px-1.5 py-0.5 rounded font-bold inline-flex items-center gap-1 transition-all ${
                audioListening ? 'bg-[#15803d] text-white' : 'bg-[#ece9df] text-[#14171a] border border-[#c8c5b8] hover:bg-[#e2dfd3]'
              }`}
              title="Hear Web Audio synthesis of live audio-events telemetry"
            >
              {audioListening ? <RiVolumeUpFill size={10} /> : <RiVolumeMuteFill size={10} />}
              <span>{audioListening ? 'LIVE SOUND ON' : 'HEAR SOUND'}</span>
            </button>
          )}
        />

        <StreamCard
          num="5"
          title="Ambulance Fleet GPS"
          topic="gps-events"
          icon={RiCompass3Fill}
          primaryVal={`${m.ambulances_active ?? 5} OSM Units Tracking`}
          roleDesc="Feeds Dijkstra origin coords & triggers signal Green-Wave"
          status="SIMULATED"
        />

        <StreamCard
          num="6"
          title="Spark Joined Vector"
          topic="fused-events"
          icon={RiDatabase2Fill}
          primaryVal={isSpark
            ? `${m.spark_fused_count || 0} Joined · Partition ${fusedP.partition ?? 0} Offset ${fusedP.offset ?? '—'}`
            : `Waiting for Spark (±30s 4-stream join)`}
          roleDesc="8-feature MLlib VectorAssembler output triggering severity ML"
          status={isSpark ? "KAFKA+SPARK" : "REPLAY"}
          accentBorder={isSpark ? "border-[#7c3aed] bg-[#faf5ff]" : "border-[#d6d3c7]"}
        />
      </div>

      <div className="mt-2 pt-1.5 border-t border-[#eceae0] flex flex-wrap items-center gap-1.5 text-[10px] font-mono text-[#4a505c]">
        <strong className="text-[#14171a]">DATA FLOW:</strong>
        <span>Streams (1+2+3+4)</span>
        <RiArrowRightLine size={12} />
        <span className="text-[#7c3aed] font-bold">Spark 2s-Bucket Inner Join</span>
        <RiArrowRightLine size={12} />
        <span>fused-events (8 features)</span>
        <RiArrowRightLine size={12} />
        <span className="text-[#c92a2a] font-bold">RF + XGBoost Severity + Dijkstra</span>
      </div>
    </div>
  );
};

export default CityPulseStreams;
