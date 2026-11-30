import React, { useState, useEffect, useCallback } from 'react';
import {
  RiVideoFill,
  RiPlayFill,
  RiPauseFill,
  RiSkipForwardFill,
  RiSkipBackFill,
  RiRestartLine,
  RiCalculatorLine,
  RiAlertFill,
  RiEyeFill,
  RiShieldCheckFill,
  RiCpuFill
} from 'react-icons/ri';
import { apiService, API_BASE } from '../services/apiService';

const YoloVideoInspector = ({ liveCctvAnalysis }) => {
  const [videos, setVideos] = useState([]);
  const [analysis, setAnalysis] = useState(liveCctvAnalysis || null);
  const [viewMode, setViewMode] = useState('annotated'); // 'annotated' | 'split'
  const [frameBust, setFrameBust] = useState(Date.now());
  const [loading, setLoading] = useState(false);
  const [confThresh, setConfThresh] = useState(0.25);
  const [iouThresh, setIouThresh] = useState(0.08);
  const [seekFrame, setSeekFrame] = useState(0);

  const loadCatalogAndCurrent = useCallback(async () => {
    try {
      const [catRes, curRes] = await Promise.all([
        apiService.getCctvVideos(),
        apiService.getCctvCurrent()
      ]);
      if (catRes?.status === 'success' && catRes.data) {
        setVideos(catRes.data);
      }
      if (curRes?.status === 'success' && curRes.data) {
        setAnalysis(curRes.data);
        setConfThresh(curRes.data.conf_threshold ?? 0.25);
        setIouThresh(curRes.data.iou_threshold ?? 0.08);
        setSeekFrame(curRes.data.frame_num ?? 0);
        setFrameBust(Date.now());
      }
    } catch (err) {
      console.error('Failed loading CCTV workbench state:', err);
    }
  }, []);

  useEffect(() => {
    loadCatalogAndCurrent();
  }, [loadCatalogAndCurrent]);

  // Keep synced with live WebSocket frames while in 'playing' mode
  useEffect(() => {
    if (!liveCctvAnalysis) return;
    if (liveCctvAnalysis.playback_mode === 'playing') {
      setAnalysis(liveCctvAnalysis);
      setSeekFrame(liveCctvAnalysis.frame_num ?? 0);
      setFrameBust(Date.now());
    }
  }, [liveCctvAnalysis]);

  const handleSelectVideo = async (videoName) => {
    setLoading(true);
    try {
      const res = await apiService.switchCctvVideo(videoName);
      if (res?.status === 'success' && res.analysis) {
        setAnalysis(res.analysis);
        setSeekFrame(res.analysis.frame_num ?? 0);
        setFrameBust(Date.now());
        const cat = await apiService.getCctvVideos();
        if (cat?.data) setVideos(cat.data);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleControl = async (action, extra = {}) => {
    setLoading(true);
    try {
      const res = await apiService.controlCctvPlayback({ action, ...extra });
      if (res?.status === 'success' && res.analysis) {
        setAnalysis(res.analysis);
        setSeekFrame(res.analysis.frame_num ?? 0);
        setFrameBust(Date.now());
      }
    } finally {
      setLoading(false);
    }
  };

  const a = analysis || {};
  const calc = a.calculation_breakdown || {};
  const detections = a.detections || [];
  const iouPairs = a.iou_pairs || [];
  const totalFrames = Math.max(1, a.total_frames || 100);
  const annotatedUrl = `${API_BASE}/api/cctv/frame?raw=false&t=${frameBust}`;
  const rawUrl = `${API_BASE}/api/cctv/frame?raw=true&t=${frameBust}`;
  const isPlaying = a.playback_mode !== 'paused';

  return (
    <div className="flex-1 flex flex-col arch-panel rounded-none border border-[#c8c5b8] bg-[#fcfbf9] overflow-hidden font-mono">
      {/* Top Workbench Header */}
      <div className="p-3.5 border-b border-[#dad7cb] bg-[#f4f3ee] flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="arch-header-badge">04</span>
            <h1 className="text-sm font-bold uppercase tracking-wider text-[#14171a]">
              YOLO VIDEO ANALYSIS & MATHEMATICAL CALCULATION INSPECTOR
            </h1>
          </div>
          <p className="text-[11px] font-sans text-[#5c6370] mt-0.5">
            Inspect individual accident & normal videos frame-by-frame, verify bounding boxes, tune YOLO/IoU thresholds, and trace live overlap equations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="bg-white border border-[#d2cfc3] px-2.5 py-1 rounded">
            <span className="text-[9px] text-[#666d7a] block">ACTIVE VIDEO</span>
            <strong className="text-[#c92a2a]">{a.video_file || 'Loading...'}</strong>
          </div>
          <div className="bg-white border border-[#d2cfc3] px-2.5 py-1 rounded">
            <span className="text-[9px] text-[#666d7a] block">FRAME / FPS</span>
            <strong>{a.frame_num ?? 0} / {totalFrames} ({a.inference_ms ?? 0} ms)</strong>
          </div>
          <div className={`px-2.5 py-1 rounded border font-bold ${
            a.collision_flag
              ? 'bg-red-50 border-red-300 text-red-700'
              : 'bg-emerald-50 border-emerald-300 text-emerald-700'
          }`}>
            <span className="text-[9px] block">HEURISTIC VERDICT</span>
            <span>{a.collision_flag ? 'OVERLAP FLAGGED' : 'NORMAL FLOW'}</span>
          </div>
        </div>
      </div>

      {/* Main 3-Column Workbench */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-3 p-3 overflow-y-auto">
        
        {/* LEFT COLUMN (3 cols): Individual Video Catalog + Interactive Threshold Tuners */}
        <div className="lg:col-span-3 flex flex-col gap-3">
          {/* Threshold Tuning Panel */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2.5">
            <div className="text-xs font-bold text-[#14171a] flex items-center gap-1.5 border-b border-[#eceae0] pb-1.5">
              <RiCpuFill className="text-[#0284c7]" size={15} />
              <span>LIVE YOLO MODEL THRESHOLDS</span>
            </div>

            <div>
              <div className="flex justify-between text-[11px] mb-1">
                <span>Detection Conf (conf):</span>
                <strong className="text-[#0284c7]">{(confThresh * 100).toFixed(0)}%</strong>
              </div>
              <input
                type="range"
                min="0.10"
                max="0.80"
                step="0.05"
                value={confThresh}
                onChange={(e) => {
                  const val = parseFloat(e.target.value);
                  setConfThresh(val);
                  handleControl('thresholds', { conf_threshold: val, iou_threshold: iouThresh });
                }}
                className="w-full accent-[#0284c7] cursor-pointer"
              />
              <div className="text-[9px] text-[#5c6370] font-sans">
                Minimum YOLOv8n probability to accept a vehicle bounding box.
              </div>
            </div>

            <div>
              <div className="flex justify-between text-[11px] mb-1">
                <span>Overlap Trigger (IoU &gt;):</span>
                <strong className="text-[#c92a2a]">{iouThresh.toFixed(2)}</strong>
              </div>
              <input
                type="range"
                min="0.02"
                max="0.40"
                step="0.02"
                value={iouThresh}
                onChange={(e) => {
                  const val = parseFloat(e.target.value);
                  setIouThresh(val);
                  handleControl('thresholds', { conf_threshold: confThresh, iou_threshold: val });
                }}
                className="w-full accent-[#c92a2a] cursor-pointer"
              />
              <div className="text-[9px] text-[#5c6370] font-sans">
                Minimum Intersection-over-Union ratio between 2 bounding boxes to flag collision overlap.
              </div>
            </div>
          </div>

          {/* Individual Video Library */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 flex-1 flex flex-col min-h-[260px]">
            <div className="text-xs font-bold text-[#14171a] flex items-center justify-between border-b border-[#eceae0] pb-1.5 mb-2">
              <span className="flex items-center gap-1.5">
                <RiVideoFill className="text-[#c92a2a]" size={15} />
                <span>INDIVIDUAL VIDEO LIBRARY</span>
              </span>
              <span className="text-[10px] text-[#5c6370]">{videos.length} CLIPS</span>
            </div>

            <div className="flex-1 overflow-y-auto space-y-1.5 pr-1 max-h-[420px]">
              <div className="text-[10px] font-bold text-[#c92a2a] uppercase pt-1">Accident Clips</div>
              {videos.filter(v => v.category === 'Accident').map(v => (
                <button
                  key={v.id}
                  disabled={loading}
                  onClick={() => handleSelectVideo(v.name)}
                  className={`w-full text-left px-2.5 py-1.5 rounded border text-[11px] flex items-center justify-between transition-all ${
                    a.video_file === v.name
                      ? 'bg-[#c92a2a] text-white border-[#a61e1e] font-bold shadow-sm'
                      : 'bg-[#fcfbf9] hover:bg-red-50 text-[#14171a] border-[#e5e2d6]'
                  }`}
                >
                  <span className="truncate">{v.name}</span>
                  <span className="text-[9px] opacity-80 shrink-0 ml-1">ACC</span>
                </button>
              ))}

              <div className="text-[10px] font-bold text-[#15803d] uppercase pt-2">Normal Traffic Clips</div>
              {videos.filter(v => v.category === 'Normal Traffic').map(v => (
                <button
                  key={v.id}
                  disabled={loading}
                  onClick={() => handleSelectVideo(v.name)}
                  className={`w-full text-left px-2.5 py-1.5 rounded border text-[11px] flex items-center justify-between transition-all ${
                    a.video_file === v.name
                      ? 'bg-[#15803d] text-white border-[#166534] font-bold shadow-sm'
                      : 'bg-[#fcfbf9] hover:bg-emerald-50 text-[#14171a] border-[#e5e2d6]'
                  }`}
                >
                  <span className="truncate">{v.name}</span>
                  <span className="text-[9px] opacity-80 shrink-0 ml-1">NORM</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* CENTER COLUMN (5 cols): Full Video Viewport, Controls & Equation Walkthrough */}
        <div className="lg:col-span-5 flex flex-col gap-3">
          <div className="bg-[#14171a] border-2 border-[#333842] rounded overflow-hidden">
            {/* Viewport Top Toolbar */}
            <div className="px-3 py-2 bg-[#1c2026] border-b border-[#333842] flex items-center justify-between text-[11px] text-gray-200">
              <div className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${isPlaying ? 'bg-emerald-400 animate-ping' : 'bg-amber-400'}`} />
                <span>{isPlaying ? 'STREAMING FRAMES' : 'PAUSED FOR FRAME INSPECTION'}</span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setViewMode('annotated')}
                  className={`px-2 py-0.5 rounded text-[10px] ${viewMode === 'annotated' ? 'bg-[#0284c7] text-white' : 'bg-[#2b303a] text-gray-300'}`}
                >
                  YOLO Overlay
                </button>
                <button
                  onClick={() => setViewMode('split')}
                  className={`px-2 py-0.5 rounded text-[10px] flex items-center gap-1 ${viewMode === 'split' ? 'bg-[#0284c7] text-white' : 'bg-[#2b303a] text-gray-300'}`}
                >
                  <RiEyeFill size={11} /> Raw vs YOLO
                </button>
              </div>
            </div>

            {/* Frame Visual Canvas */}
            <div className={`bg-black p-2 grid ${viewMode === 'split' ? 'grid-cols-2 gap-2' : 'grid-cols-1'}`}>
              {viewMode === 'split' && (
                <div className="relative aspect-video bg-[#0b0d0f] border border-gray-800 flex items-center justify-center">
                  <img src={rawUrl} alt="Raw Camera Frame" className="w-full h-full object-contain" />
                  <span className="absolute top-1.5 left-1.5 bg-black/75 text-gray-300 text-[9px] px-1.5 py-0.5 rounded">
                    RAW INPUT ({a.resolution?.[0]}x{a.resolution?.[1]})
                  </span>
                </div>
              )}
              <div className="relative aspect-video bg-[#0b0d0f] border border-gray-800 flex items-center justify-center">
                <img src={annotatedUrl} alt="YOLO Annotated Frame" className="w-full h-full object-contain" />
                <span className="absolute top-1.5 left-1.5 bg-black/75 text-emerald-400 text-[9px] px-1.5 py-0.5 rounded">
                  YOLOv8n ({a.model_name || 'yolov8n.pt'})
                </span>
              </div>
            </div>

            {/* Frame Scrubber & Playback Controls */}
            <div className="p-3 bg-[#1c2026] border-t border-[#333842] space-y-2 text-white">
              <div className="flex items-center gap-3 text-[11px]">
                <span className="text-gray-400 shrink-0">Frame {a.frame_num ?? 0}</span>
                <input
                  type="range"
                  min={0}
                  max={Math.max(1, totalFrames - 1)}
                  value={seekFrame}
                  onChange={(e) => {
                    const f = parseInt(e.target.value, 10);
                    setSeekFrame(f);
                    handleControl('seek', { frame_num: f });
                  }}
                  className="flex-1 accent-[#00e5ff] cursor-pointer"
                />
                <span className="text-gray-400 shrink-0">{totalFrames}</span>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => handleControl('prev')}
                    disabled={loading}
                    className="px-2.5 py-1.5 bg-[#2b303a] hover:bg-[#3a414e] rounded text-[11px] flex items-center gap-1"
                    title="Step backward 1 frame"
                  >
                    <RiSkipBackFill size={14} /> Prev
                  </button>
                  <button
                    onClick={() => handleControl(isPlaying ? 'pause' : 'play')}
                    disabled={loading}
                    className={`px-3 py-1.5 rounded text-[11px] font-bold flex items-center gap-1 ${
                      isPlaying ? 'bg-amber-600 hover:bg-amber-700' : 'bg-emerald-600 hover:bg-emerald-700'
                    }`}
                  >
                    {isPlaying ? <><RiPauseFill size={14} /> Pause</> : <><RiPlayFill size={14} /> Play</>}
                  </button>
                  <button
                    onClick={() => handleControl('step')}
                    disabled={loading}
                    className="px-2.5 py-1.5 bg-[#0284c7] hover:bg-[#0369a1] rounded text-[11px] font-bold flex items-center gap-1"
                    title="Pause and step exact next frame"
                  >
                    Next Frame <RiSkipForwardFill size={14} />
                  </button>
                </div>

                <button
                  onClick={() => handleControl('reset')}
                  disabled={loading}
                  className="px-2.5 py-1.5 bg-[#2b303a] hover:bg-[#3a414e] rounded text-[11px] flex items-center gap-1"
                >
                  <RiRestartLine size={13} /> Reset
                </button>
              </div>
            </div>
          </div>

          {/* Step-by-Step Formula & Decision Walkthrough */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 space-y-2 text-[11px]">
            <div className="font-bold text-[#14171a] flex items-center gap-1.5 border-b border-[#eceae0] pb-1.5">
              <RiCalculatorLine className="text-[#8b5cf6]" size={15} />
              <span>STEP-BY-STEP FRAME ANOMALY & PIPELINE MATH</span>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="bg-[#f4f3ee] p-2 rounded border border-[#e5e2d6]">
                <div className="text-[9px] text-[#666d7a]">PREPROCESS</div>
                <strong>{a.preprocess_ms ?? 0} ms</strong>
              </div>
              <div className="bg-[#f4f3ee] p-2 rounded border border-[#e5e2d6]">
                <div className="text-[9px] text-[#666d7a]">YOLO INFERENCE</div>
                <strong className="text-[#0284c7]">{a.inference_ms ?? 0} ms</strong>
              </div>
              <div className="bg-[#f4f3ee] p-2 rounded border border-[#e5e2d6]">
                <div className="text-[9px] text-[#666d7a]">NMS POSTPROCESS</div>
                <strong>{a.postprocess_ms ?? 0} ms</strong>
              </div>
            </div>

            <div className="p-2.5 bg-[#14171a] text-emerald-300 rounded text-[10px] space-y-1">
              <div className="text-gray-400">// Live Evaluation on Frame #{a.frame_num ?? 0}</div>
              <div>1. Base Prior Score = 0.15</div>
              <div>2. Vehicles Detected (COCO classes 2,3,5,7) = <strong className="text-white">{a.vehicles_detected ?? 0}</strong> {calc.density_boost_applied ? '➔ >4 vehicles (+density boost to 0.65)' : '➔ <=4 (no density boost)'}</div>
              <div>3. Max Pairwise IoU Observed = <strong className="text-amber-300">{calc.max_iou_observed ?? 0}</strong> vs Threshold <strong className="text-white">{calc.iou_threshold ?? iouThresh}</strong></div>
              <div>4. Final Anomaly Score = <strong className={a.collision_flag ? 'text-red-400' : 'text-emerald-400'}>{a.anomaly_score ?? 0.15}</strong> ({a.collision_flag ? 'TRIGGERED -> Candidate Event' : 'BELOW TRIGGER'})</div>
            </div>

            <div className="text-[10px] font-sans text-[#5c6370] bg-[#f4f3ee] p-2 rounded border border-[#e5e2d6]">
              <strong>Downstream Flow:</strong> {calc.downstream_flow || 'YOLO frame -> Kafka cctv-events -> PySpark spatial-temporal join -> fused-events -> RF & XGBoost'}
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN (4 cols): Per-Vehicle BBox Table & Pairwise IoU Equation Table */}
        <div className="lg:col-span-4 flex flex-col gap-3">
          {/* Detected Objects Table */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3">
            <div className="text-xs font-bold text-[#14171a] flex items-center justify-between border-b border-[#eceae0] pb-1.5 mb-2">
              <span className="flex items-center gap-1.5">
                <RiShieldCheckFill className="text-[#0284c7]" size={15} />
                <span>DETECTED VEHICLES IN FRAME ({detections.length})</span>
              </span>
              <span className="text-[10px] text-[#5c6370]">C:{a.cars ?? 0} T:{a.trucks ?? 0} M:{a.motorcycles ?? 0} B:{a.buses ?? 0}</span>
            </div>

            <div className="overflow-x-auto max-h-[210px]">
              <table className="w-full text-left border-collapse text-[10px]">
                <thead>
                  <tr className="bg-[#f4f3ee] border-b border-[#e5e2d6]">
                    <th className="p-1.5">ID / Class</th>
                    <th className="p-1.5">Conf</th>
                    <th className="p-1.5">BBox [x1,y1,x2,y2]</th>
                    <th className="p-1.5">Area</th>
                    <th className="p-1.5">Move</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#eceae0]">
                  {detections.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="p-3 text-center text-[#5c6370]">
                        No vehicles above {(confThresh * 100).toFixed(0)}% confidence in current frame.
                      </td>
                    </tr>
                  ) : (
                    detections.map(d => (
                      <tr key={d.id} className="hover:bg-[#faf9f5]">
                        <td className="p-1.5 font-bold text-[#14171a]">#{d.id} {d.label}</td>
                        <td className="p-1.5 text-[#0284c7] font-bold">{d.conf_pct}%</td>
                        <td className="p-1.5 text-[#5c6370]">[{d.bbox.join(', ')}]</td>
                        <td className="p-1.5">{d.area_px.toLocaleString()}px²</td>
                        <td className="p-1.5">{d.displacement_px}px</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Pairwise IoU Calculation Matrix */}
          <div className="bg-white border border-[#d6d3c7] rounded p-3 flex-1 flex flex-col">
            <div className="text-xs font-bold text-[#14171a] flex items-center justify-between border-b border-[#eceae0] pb-1.5 mb-2">
              <span className="flex items-center gap-1.5">
                <RiAlertFill className="text-[#c92a2a]" size={15} />
                <span>PAIRWISE IoU OVERLAP CALCULATIONS</span>
              </span>
              <span className="text-[10px] text-[#5c6370]">{iouPairs.length} PAIRS</span>
            </div>

            <div className="text-[10px] bg-[#f4f3ee] p-1.5 rounded border border-[#e5e2d6] mb-2 text-[#333]">
              Formula: <code>IoU(A, B) = Area(A ∩ B) / (Area(A) + Area(B) - Area(A ∩ B))</code>
            </div>

            <div className="overflow-x-auto flex-1 max-h-[260px]">
              <table className="w-full text-left border-collapse text-[10px]">
                <thead>
                  <tr className="bg-[#f4f3ee] border-b border-[#e5e2d6]">
                    <th className="p-1.5">Pair</th>
                    <th className="p-1.5">Inter px²</th>
                    <th className="p-1.5">Union px²</th>
                    <th className="p-1.5">IoU</th>
                    <th className="p-1.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#eceae0]">
                  {iouPairs.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="p-3 text-center text-[#5c6370]">
                        Need at least 2 detected vehicles in frame to compute pairwise overlap.
                      </td>
                    </tr>
                  ) : (
                    iouPairs.map((p, idx) => (
                      <tr key={idx} className={p.triggered ? 'bg-red-50' : 'hover:bg-[#faf9f5]'}>
                        <td className="p-1.5 font-semibold text-[#14171a]">{p.pair}</td>
                        <td className="p-1.5">{p.intersection_px.toLocaleString()}</td>
                        <td className="p-1.5">{p.union_px.toLocaleString()}</td>
                        <td className={`p-1.5 font-bold ${p.triggered ? 'text-[#c92a2a]' : 'text-[#333]'}`}>
                          {p.iou.toFixed(4)}
                        </td>
                        <td className="p-1.5">
                          <span className={`px-1.5 py-0.2 rounded text-[9px] font-bold ${
                            p.triggered ? 'bg-[#c92a2a] text-white' : 'bg-gray-200 text-gray-700'
                          }`}>
                            {p.triggered ? 'TRIGGER' : 'CLEAR'}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
};

export default YoloVideoInspector;
