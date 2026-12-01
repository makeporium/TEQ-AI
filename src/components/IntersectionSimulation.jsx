import React, { useRef, useEffect, useState } from 'react';
import { RiRadarLine } from 'react-icons/ri';

const IntersectionSimulation = ({ intersectionState, onSignalOverride }) => {
  const canvasRef = useRef(null);
  const [logs, setLogs] = useState([]);
  const [densitiesState, setDensitiesState] = useState({ North: 1, South: 1, East: 2, West: 1 });
  const [lightsState, setLightsState] = useState({ North: 'GREEN', South: 'GREEN', East: 'RED', West: 'RED' });

  const stateRef = useRef({
    cars: [],
    lights: { North: 'GREEN', South: 'GREEN', East: 'RED', West: 'RED' },
    densities: { North: 1, South: 1, East: 2, West: 1 },
    preemption: false,
    preemptionUnit: null
  });

  const addLog = (msg, isCritical = false) => {
    setLogs(prev => [...prev.slice(-6), { id: Date.now() + Math.random(), time: new Date().toLocaleTimeString(), msg, isCritical }]);
  };

  // Sync live backend signal phase, Green Wave preemption & LSTM densities
  useEffect(() => {
    if (!intersectionState) return;
    const ns = intersectionState.ns_light || 'GREEN';
    const ew = intersectionState.ew_light || 'RED';
    const prevNs = stateRef.current.lights.North;
    stateRef.current.lights = { North: ns, South: ns, East: ew, West: ew };
    stateRef.current.preemption = Boolean(intersectionState.preemption_active);
    stateRef.current.preemptionUnit = intersectionState.preemption_unit || null;

    if (intersectionState.densities) {
      stateRef.current.densities = intersectionState.densities;
      setDensitiesState(intersectionState.densities);
    }
    setLightsState({ North: ns, South: ns, East: ew, West: ew });

    if (ns !== prevNs || intersectionState.preemption_active) {
      addLog(
        intersectionState.reason || `Synced backend controller -> N/S:${ns}, E/W:${ew}`,
        Boolean(intersectionState.preemption_active)
      );
    }
  }, [intersectionState]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    let animationFrameId;

    const width = canvas.width;
    const height = canvas.height;
    const cx = width / 2;
    const cy = height / 2;
    const laneWidth = 44;

    const spawnInterval = setInterval(() => {
      const dirs = ['North', 'South', 'East', 'West'];
      const dMap = stateRef.current.densities;
      const dir = dirs[Math.floor(Math.random() * dirs.length)];
      const dirWeight = Math.min(0.9, 0.35 + (dMap[dir] || 1) * 0.08);

      if (Math.random() < dirWeight) {
        let x, y, dx, dy;
        switch (dir) {
          case 'North': x = cx - laneWidth / 2; y = 0; dx = 0; dy = 2.2; break;
          case 'South': x = cx + laneWidth / 2; y = height; dx = 0; dy = -2.2; break;
          case 'East': x = width; y = cy - laneWidth / 2; dx = -2.2; dy = 0; break;
          case 'West': x = 0; y = cy + laneWidth / 2; dx = 2.2; dy = 0; break;
          default: break;
        }
        const isAmbulance = stateRef.current.preemption && Math.random() < 0.15;
        stateRef.current.cars.push({ id: Math.random(), dir, x, y, dx, dy, speed: 2.2, isAmbulance });
      }
    }, 750);

    const render = () => {
      ctx.fillStyle = '#0a0d14';
      ctx.fillRect(0, 0, width, height);

      ctx.strokeStyle = 'rgba(56, 189, 248, 0.05)';
      ctx.lineWidth = 1;
      for (let x = 0; x < width; x += 25) {
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke();
      }
      for (let y = 0; y < height; y += 25) {
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke();
      }

      ctx.fillStyle = '#171c26';
      ctx.fillRect(cx - laneWidth, 0, laneWidth * 2, height);
      ctx.fillRect(0, cy - laneWidth, width, laneWidth * 2);

      ctx.strokeStyle = stateRef.current.preemption ? 'rgba(16, 185, 129, 0.5)' : 'rgba(56, 189, 248, 0.25)';
      ctx.lineWidth = 2;
      ctx.strokeRect(cx - laneWidth, 0, laneWidth * 2, height);
      ctx.strokeRect(0, cy - laneWidth, width, laneWidth * 2);

      ctx.fillStyle = '#1e2433';
      ctx.fillRect(cx - laneWidth, cy - laneWidth, laneWidth * 2, laneWidth * 2);

      ctx.strokeStyle = '#e2e8f0';
      ctx.setLineDash([8, 8]);
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(cx, 0); ctx.lineTo(cx, cy - laneWidth);
      ctx.moveTo(cx, cy + laneWidth); ctx.lineTo(cx, height);
      ctx.moveTo(0, cy); ctx.lineTo(cx - laneWidth, cy);
      ctx.moveTo(cx + laneWidth, cy); ctx.lineTo(width, cy);
      ctx.stroke();
      ctx.setLineDash([]);

      const drawLight = (x, y, color) => {
        const isGreen = color === 'GREEN';
        const hex = isGreen ? '#00f090' : '#ff2a5f';
        ctx.save();
        ctx.shadowColor = hex;
        ctx.shadowBlur = 12;
        ctx.fillStyle = hex;
        ctx.beginPath();
        ctx.arc(x, y, 7, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      };

      drawLight(cx - laneWidth - 14, cy - laneWidth - 14, stateRef.current.lights.North);
      drawLight(cx + laneWidth + 14, cy + laneWidth + 14, stateRef.current.lights.South);
      drawLight(cx + laneWidth + 14, cy - laneWidth - 14, stateRef.current.lights.East);
      drawLight(cx - laneWidth - 14, cy + laneWidth + 14, stateRef.current.lights.West);

      const cars = stateRef.current.cars;
      for (let i = 0; i < cars.length; i++) {
        const car = cars[i];
        const stopDistance = 45;
        let shouldStop = false;

        if (stateRef.current.lights[car.dir] === 'RED' && !car.isAmbulance) {
          if (car.dir === 'North' && car.y > cy - laneWidth - stopDistance && car.y < cy) shouldStop = true;
          if (car.dir === 'South' && car.y < cy + laneWidth + stopDistance && car.y > cy) shouldStop = true;
          if (car.dir === 'East' && car.x < cx + laneWidth + stopDistance && car.x > cx) shouldStop = true;
          if (car.dir === 'West' && car.x > cx - laneWidth - stopDistance && car.x < cx) shouldStop = true;
        }

        for (let j = 0; j < cars.length; j++) {
          if (i === j) continue;
          const other = cars[j];
          if (car.dir === other.dir) {
            const dist = Math.abs((car.x - other.x) + (car.y - other.y));
            if (car.dir === 'North' && other.y > car.y && dist < 32) shouldStop = true;
            if (car.dir === 'South' && other.y < car.y && dist < 32) shouldStop = true;
            if (car.dir === 'East' && other.x < car.x && dist < 32) shouldStop = true;
            if (car.dir === 'West' && other.x > car.x && dist < 32) shouldStop = true;
          }
        }

        car.speed = shouldStop ? Math.max(0, car.speed - 0.25) : Math.min(2.6, car.speed + 0.14);

        if (car.dir === 'North') car.y += car.speed;
        if (car.dir === 'South') car.y -= car.speed;
        if (car.dir === 'East') car.x -= car.speed;
        if (car.dir === 'West') car.x += car.speed;

        const isWaiting = car.speed < 0.5;
        const carColor = car.isAmbulance ? '#ef4444' : (isWaiting ? '#ffaa00' : '#00e5ff');

        ctx.save();
        ctx.fillStyle = carColor;
        ctx.shadowColor = carColor;
        ctx.shadowBlur = car.isAmbulance ? 12 : 6;
        ctx.beginPath();
        ctx.roundRect(car.x - 7, car.y - 7, 14, 14, 3);
        ctx.fill();
        ctx.restore();
      }

      stateRef.current.cars = cars.filter(c => c.x > -50 && c.x < width + 50 && c.y > -50 && c.y < height + 50);
      animationFrameId = window.requestAnimationFrame(render);
    };
    render();

    return () => {
      window.cancelAnimationFrame(animationFrameId);
      clearInterval(spawnInterval);
    };
  }, []);

  return (
    <div className="flex flex-col lg:flex-row gap-4 h-full">
      {/* Visual Canvas Area */}
      <div className="arch-panel border border-[#c8c5b8] bg-[#14171a] text-white p-4 flex-1 flex flex-col items-center justify-center relative overflow-hidden">
        <div className="w-full flex flex-wrap items-center justify-between pb-3 mb-2 border-b border-gray-800 text-xs font-mono">
          <div className="flex items-center gap-2 text-cyan-300">
            <RiRadarLine className="animate-spin" style={{ animationDuration: '6s' }} size={16} />
            <span className="font-bold">SYNCED SIGNAL AI: {intersectionState?.corridor_name || 'CENTRAL DELHI JUNCTION'}</span>
          </div>
          <div className="flex items-center gap-3 text-[11px]">
            <span className={`px-2 py-0.5 rounded font-bold text-[10px] ${
              intersectionState?.preemption_active ? 'bg-emerald-600 text-white animate-pulse' : 'bg-sky-700 text-white'
            }`}>
              {intersectionState?.mode_label || (intersectionState?.preemption_active ? `GREEN WAVE (${intersectionState.preemption_unit})` : 'ADAPTIVE QUEUE BALANCING')}
            </span>
            <span className="flex items-center gap-1.5 text-white">
              <span className={`w-2 h-2 rounded-full ${lightsState.North === 'GREEN' ? 'bg-emerald-400' : 'bg-rose-500'}`} />
              N/S: <strong>{lightsState.North}</strong>
            </span>
            <span className="flex items-center gap-1.5 text-white">
              <span className={`w-2 h-2 rounded-full ${lightsState.East === 'GREEN' ? 'bg-emerald-400' : 'bg-rose-500'}`} />
              E/W: <strong>{lightsState.East}</strong>
            </span>
          </div>
        </div>

        <canvas
          ref={canvasRef}
          width={620}
          height={440}
          className="border border-gray-800 bg-[#0a0d14] max-w-full"
        />

        <div className="w-full pt-2 mt-2 border-t border-gray-800 flex flex-wrap justify-between gap-2 text-[11px] font-mono text-gray-300">
          <span>Controller Decision: <strong className="text-amber-300">{intersectionState?.reason || 'Syncing WebSocket telemetry...'}</strong></span>
          <span>LSTM Corridor Speed: <strong className="text-cyan-300">{intersectionState?.lstm_corridor_speed_kmh ?? '—'} km/h</strong></span>
        </div>
      </div>

      {/* Right Control Telemetry */}
      <div className="w-full lg:w-96 arch-panel border border-[#c8c5b8] bg-[#fcfbf9] p-4 flex flex-col gap-3 font-mono text-xs">
        <div className="font-bold text-[#14171a] border-b border-[#dad7cb] pb-2 uppercase">
          WHAT THIS SIGNAL CONTROLLER DOES
        </div>
        <p className="text-[11px] font-sans text-[#4a505c] leading-snug">
          Every 2.5s the backend balances <strong>N/S vs E/W queue loads</strong> computed from live YOLO vehicle counts + LSTM corridor delays, and automatically triggers <strong>Green-Wave Preemption</strong> whenever an ambulance is dispatched.
        </p>

        <div className="grid grid-cols-2 gap-2">
          {Object.entries(densitiesState).map(([dir, val]) => (
            <div key={dir} className="p-2 bg-[#f4f3ee] border border-[#d6d3c7] rounded">
              <div className="text-[10px] text-[#5c6370] uppercase">{dir} Approach</div>
              <div className="text-base font-bold text-[#14171a]">{val} <span className="text-[10px] font-normal text-[#5c6370]">veh queued</span></div>
              <div className={`text-[10px] font-bold ${lightsState[dir] === 'GREEN' ? 'text-[#15803d]' : 'text-[#c92a2a]'}`}>
                SIGNAL: {lightsState[dir]}
              </div>
            </div>
          ))}
        </div>

        {/* Formula Breakdown */}
        <div className="p-2.5 bg-[#f8fafc] border border-[#cbd5e1] rounded text-[10px] space-y-1">
          <div className="font-bold text-[#14171a]">Live Queue Calculation Formula:</div>
          <div>N/S Queue: <code>{intersectionState?.formula_breakdown?.ns_formula || 'yolo_veh + ns_delay // 2'}</code></div>
          <div>E/W Queue: <code>{intersectionState?.formula_breakdown?.ew_formula || '3 + ew_delay / 2'}</code></div>
          <div>YOLO Vehicles: <strong>{intersectionState?.yolo_vehicles_observed ?? 0}</strong> · Diversion: <strong>{intersectionState?.diversion_active ? 'YES' : 'NO'}</strong></div>
        </div>

        {/* Manual Demo Override Controls */}
        {onSignalOverride && (
          <div className="grid grid-cols-3 gap-1.5 text-[10px]">
            <button onClick={() => onSignalOverride('NS')} className="py-1.5 px-1 bg-[#15803d] hover:bg-[#166534] text-white rounded font-bold">Force N/S</button>
            <button onClick={() => onSignalOverride('EW')} className="py-1.5 px-1 bg-[#0284c7] hover:bg-[#0369a1] text-white rounded font-bold">Force E/W</button>
            <button onClick={() => onSignalOverride(null)} className="py-1.5 px-1 bg-[#14171a] hover:bg-[#333] text-white rounded font-bold">Auto AI</button>
          </div>
        )}

        <div className="flex-1 bg-[#14171a] text-gray-200 p-2.5 rounded overflow-y-auto space-y-1.5 text-[10px]">
          <div className="text-cyan-400 font-bold uppercase border-b border-gray-800 pb-1">Signal Preemption Log</div>
          {logs.length === 0 ? (
            <div className="text-gray-500">Listening to backend /ws/telemetry signal phases...</div>
          ) : (
            logs.map(l => (
              <div key={l.id} className={l.isCritical ? 'text-emerald-300 font-bold' : 'text-gray-300'}>
                <span className="text-gray-500">[{l.time}]</span> {l.msg}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export default IntersectionSimulation;
