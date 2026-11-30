import React from 'react';
import {
  RiArrowRightLine,
  RiDatabase2Fill,
  RiCpuFill,
  RiBrainFill,
  RiRouteFill,
  RiFlashlightFill,
  RiRadarFill
} from 'react-icons/ri';

const PipelineNode = ({ title, desc, icon: Icon, tag }) => {
  const isLive = tag === 'LIVE' || tag === 'ACTIVE';
  return (
    <div className="flex-1 flex items-center">
      <div className="w-full bg-[#fcfbf9] border border-[#d6d3c7] p-2 rounded flex flex-col justify-between hover:border-[#14171a] transition-all">
        <div className="flex items-center justify-between mb-1 text-[10px] font-mono">
          <span className="font-bold text-[#14171a] flex items-center gap-1">
            <Icon size={12} className="text-[#0284c7]" />
            {title}
          </span>
          {tag && (
            <span className={`text-[8px] px-1 py-0.2 rounded border font-bold ${
              isLive
                ? 'bg-[#dcfce7] text-[#15803d] border-[#86efac]'
                : 'bg-[#f4f3ee] text-[#5c6370] border-[#e2dfd5]'
            }`}>
              {tag}
            </span>
          )}
        </div>
        <div className="text-[10px] font-sans text-[#5c6370] leading-tight">
          {desc}
        </div>
      </div>
    </div>
  );
};

const DataPipelineFlow = ({ onOpenPipelineDetails, streamMetrics }) => {
  const m = streamMetrics || {};
  const kafkaOn = Boolean(m.kafka_connected);
  const sparkOn = Boolean(m.spark_connected);

  return (
    <div className="arch-panel rounded-none border border-[#c8c5b8] bg-[#fcfbf9] p-3">
      {/* Header */}
      <div className="flex items-center justify-between mb-2.5 pb-2 border-b border-[#dad7cb]">
        <div className="flex items-center gap-2">
          <span className="arch-header-badge">05</span>
          <div>
            <h2 className="text-xs font-bold font-mono uppercase tracking-wider text-[#14171a]">
              DATA PIPELINE
            </h2>
            <span className="text-[10px] font-mono text-[#5c6370]">
              FROM SENSORS TO ACTIONS
            </span>
          </div>
        </div>

        <button
          onClick={onOpenPipelineDetails}
          className="text-[10px] font-mono font-bold text-[#0284c7] hover:underline flex items-center gap-1"
        >
          <span>VIEW PIPELINE DETAILS</span>
          <span>➔</span>
        </button>
      </div>

      {/* Connected Architecture Chain */}
      <div className="flex flex-col md:flex-row items-center gap-2 font-mono">
        <PipelineNode
          title="DATA SOURCES"
          desc="Recorded YOLOv8 video, Open-Meteo weather, simulated GPS/road/audio"
          icon={RiRadarFill}
          tag="ACTIVE"
        />

        <RiArrowRightLine className="text-[#8e8a7c] shrink-0 hidden md:block" size={16} />

        <PipelineNode
          title="KAFKA"
          desc={kafkaOn ? `KRaft connected (${m.kafka_published || 0} published across 5 topics)` : 'Broker offline — run START_SYSTEM.bat'}
          icon={RiDatabase2Fill}
          tag={kafkaOn ? 'LIVE' : 'OFFLINE'}
        />

        <RiArrowRightLine className="text-[#8e8a7c] shrink-0 hidden md:block" size={16} />

        <PipelineNode
          title="SPARK"
          desc={sparkOn ? `Structured Streaming joined ${m.spark_fused_count || 0} vectors -> fused-events` : (m.spark_enabled ? 'Waiting for first fused batch...' : 'Spark sink not active yet')}
          icon={RiCpuFill}
          tag={sparkOn ? 'LIVE' : 'STANDBY'}
        />

        <RiArrowRightLine className="text-[#8e8a7c] shrink-0 hidden md:block" size={16} />

        <PipelineNode
          title="ML MODELS"
          desc="Random Forest, XGBoost SMOTE, PyTorch LSTM, TF-IDF NLP active"
          icon={RiBrainFill}
          tag="4x INFERENCE"
        />

        <RiArrowRightLine className="text-[#8e8a7c] shrink-0 hidden md:block" size={16} />

        <PipelineNode
          title="DECISION ENGINE"
          desc="6,792-node OSM MultiDiGraph Dijkstra + localized incident penalties"
          icon={RiRouteFill}
          tag="ACTIVE"
        />

        <RiArrowRightLine className="text-[#8e8a7c] shrink-0 hidden md:block" size={16} />

        <PipelineNode
          title="ACTIONS"
          desc="Live dispatch, computed diversion detour, signal preemption & audit PDF"
          icon={RiFlashlightFill}
          tag="LIVE"
        />
      </div>
    </div>
  );
};

export default DataPipelineFlow;
