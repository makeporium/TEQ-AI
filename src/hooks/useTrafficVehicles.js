import { useEffect, useMemo, useRef, useState } from 'react';

export const FALLBACK_CORRIDOR_PATHS = [
  {
    id: 'COR-CP-IG',
    name: 'Connaught Circle -> Barakhamba -> India Gate',
    axis: 'NS',
    base_speed_kmh: 44,
    polyline: [
      [28.6315, 77.2167],
      [28.6305, 77.2225],
      [28.6295, 77.2285],
      [28.6215, 77.2292],
      [28.6129, 77.2295]
    ]
  },
  {
    id: 'COR-CP-ITO',
    name: 'Connaught Circle -> Barakhamba -> ITO',
    axis: 'EW',
    base_speed_kmh: 42,
    polyline: [
      [28.6315, 77.2167],
      [28.6295, 77.2285],
      [28.6291, 77.2345],
      [28.6289, 77.2400]
    ]
  },
  {
    id: 'COR-ITO-LD',
    name: 'ITO Junction -> India Gate -> Lodhi Rd',
    axis: 'NS',
    base_speed_kmh: 46,
    polyline: [
      [28.6289, 77.2400],
      [28.6210, 77.2340],
      [28.6129, 77.2295],
      [28.6005, 77.2250],
      [28.5890, 77.2210]
    ]
  },
  {
    id: 'COR-LD-CK',
    name: 'Lodhi Rd -> Chanakyapuri Corridor',
    axis: 'EW',
    base_speed_kmh: 48,
    polyline: [
      [28.5890, 77.2210],
      [28.5940, 77.2080],
      [28.5990, 77.1950]
    ]
  },
  {
    id: 'COR-CK-CP',
    name: 'Chanakyapuri -> RML -> Connaught Circle',
    axis: 'NS',
    base_speed_kmh: 43,
    polyline: [
      [28.5990, 77.1950],
      [28.6130, 77.1985],
      [28.6258, 77.2020],
      [28.6290, 77.2095],
      [28.6315, 77.2167]
    ]
  },
  {
    id: 'COR-IG-AIIMS',
    name: 'India Gate -> AIIMS Trauma Corridor',
    axis: 'NS',
    base_speed_kmh: 47,
    polyline: [
      [28.6129, 77.2295],
      [28.5890, 77.2210],
      [28.5780, 77.2150],
      [28.5685, 77.2090]
    ]
  },
  {
    id: 'COR-PUSA-CP-MH',
    name: 'Pusa Rd / Karol Bagh -> RML -> CP -> Mandi House',
    axis: 'EW',
    base_speed_kmh: 43,
    polyline: [
      [28.6380, 77.1910],
      [28.6258, 77.2020],
      [28.6315, 77.2167],
      [28.6258, 77.2345]
    ]
  },
  {
    id: 'COR-PRAGATI-IG-KHAN',
    name: 'ITO -> Pragati Maidan -> India Gate -> Khan Market',
    axis: 'NS',
    base_speed_kmh: 45,
    polyline: [
      [28.6289, 77.2400],
      [28.6140, 77.2460],
      [28.6129, 77.2295],
      [28.6001, 77.2270]
    ]
  },
  {
    id: 'COR-MOTI-CK-RML',
    name: 'Moti Bagh -> Chanakyapuri -> Patel Chowk',
    axis: 'NS',
    base_speed_kmh: 49,
    polyline: [
      [28.5890, 77.1820],
      [28.5990, 77.1950],
      [28.6225, 77.2120]
    ]
  },
  {
    id: 'COR-AIIMS-SE-LD',
    name: 'AIIMS -> South Extension -> Lodhi Rd -> Khan Market',
    axis: 'EW',
    base_speed_kmh: 44,
    polyline: [
      [28.5740, 77.2090],
      [28.5790, 77.2240],
      [28.5890, 77.2210],
      [28.6001, 77.2270]
    ]
  }
];

export const FALLBACK_SIGNALS = [
  { id: 'SIG-DEL-IG-01', name: 'India Gate C-Hexagon', lat: 28.6129, lng: 77.2295, primary_axis: 'NS', ns_light: 'GREEN', ew_light: 'RED', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 4, ew_queue: 3, lstm_speed_kmh: 45, reason: 'Adaptive Priority -> N/S' },
  { id: 'SIG-DEL-CP-02', name: 'Connaught Outer Circle', lat: 28.6315, lng: 77.2167, primary_axis: 'EW', ns_light: 'RED', ew_light: 'GREEN', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 3, ew_queue: 5, lstm_speed_kmh: 39, reason: 'Adaptive Priority -> E/W' },
  { id: 'SIG-DEL-BK-03', name: 'Barakhamba Road', lat: 28.6295, lng: 77.2285, primary_axis: 'EW', ns_light: 'RED', ew_light: 'GREEN', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 2, ew_queue: 4, lstm_speed_kmh: 44, reason: 'Adaptive Priority -> E/W' },
  { id: 'SIG-DEL-ITO-04', name: 'ITO Junction', lat: 28.6289, lng: 77.2400, primary_axis: 'EW', ns_light: 'GREEN', ew_light: 'RED', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 4, ew_queue: 3, lstm_speed_kmh: 41, reason: 'Adaptive Priority -> N/S' },
  { id: 'SIG-DEL-LD-05', name: 'Lodhi Road Corridor', lat: 28.5890, lng: 77.2210, primary_axis: 'NS', ns_light: 'GREEN', ew_light: 'RED', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 3, ew_queue: 2, lstm_speed_kmh: 48, reason: 'Adaptive Priority -> N/S' },
  { id: 'SIG-DEL-CK-06', name: 'Chanakyapuri Corridor', lat: 28.5990, lng: 77.1950, primary_axis: 'NS', ns_light: 'RED', ew_light: 'GREEN', mode_label: 'ADAPTIVE QUEUE BALANCING', ns_queue: 2, ew_queue: 3, lstm_speed_kmh: 46, reason: 'Adaptive Priority -> E/W' }
];

const CARS_PER_CORRIDOR = 12; // 12 x 10 citywide OSM corridors = 120 continuous vehicles across Central/South Delhi

const approxDistKm = (lat1, lng1, lat2, lng2) =>
  Math.hypot((lat1 - lat2) * 111.0, (lng1 - lng2) * 97.0);

const corridorPassesNearPoint = (polyline, targetLat, targetLng, maxKm = 1.6) => {
  if (!polyline || targetLat == null || targetLng == null) return false;
  for (const pt of polyline) {
    if (approxDistKm(pt[0], pt[1], targetLat, targetLng) <= maxKm) return true;
  }
  return false;
};

const interpolatePolyline = (polyline, t) => {
  if (!polyline || polyline.length === 0) return [28.6139, 77.215];
  if (polyline.length === 1) return polyline[0];
  const clamped = Math.max(0, Math.min(1, t));
  const scaled = clamped * (polyline.length - 1);
  const idx = Math.min(polyline.length - 2, Math.floor(scaled));
  const frac = scaled - idx;
  const p0 = polyline[idx];
  const p1 = polyline[idx + 1];
  return [
    p0[0] + (p1[0] - p0[0]) * frac,
    p0[1] + (p1[1] - p0[1]) * frac
  ];
};

const createInitialSeeds = (corridorCount) => {
  const seeds = [];
  for (let cIdx = 0; cIdx < corridorCount; cIdx++) {
    for (let k = 0; k < CARS_PER_CORRIDOR; k++) {
      const jitter = ((cIdx * 13 + k * 7) % 11) * 0.004;
      seeds.push({
        id: `VEH-${cIdx + 1}-${k + 1}`,
        corridorIdx: cIdx,
        t: ((k / CARS_PER_CORRIDOR) + cIdx * 0.05 + jitter) % 1.0,
        dir: k % 2 === 0 ? 1 : -1,
        laneOffset: (k % 2 === 0 ? 1 : -1) * 0.00024,
        divertEligible: k % 2 === 0,
        speedKmh: 42,
        status: 'FREE_FLOW'
      });
    }
  }
  return seeds;
};

/**
 * Mesoscopic continuous vehicle simulation driven by backend corridor speeds, active red/green signals,
 * incident congestion radii, and localized OSM diversion detours.
 */
export const useTrafficVehicles = ({
  corridorRoadPaths = [],
  activeDiversion = null,
  trafficSignals = [],
  incidents = [],
  corridorDelays = [],
  speedMultiplier = 1,
  enabled = true
}) => {
  const effectiveCorridors = corridorRoadPaths?.length > 0 ? corridorRoadPaths : FALLBACK_CORRIDOR_PATHS;
  const effectiveSignals = trafficSignals?.length > 0 ? trafficSignals : FALLBACK_SIGNALS;
  const hasDiversion = Boolean(activeDiversion?.polyline && activeDiversion.polyline.length > 1);
  const corridorCount = effectiveCorridors.length;

  const vehiclesRef = useRef(null);
  if (!vehiclesRef.current || vehiclesRef.current.length !== corridorCount * CARS_PER_CORRIDOR) {
    vehiclesRef.current = createInitialSeeds(corridorCount);
  }

  const latestEnvRef = useRef({
    effectiveCorridors,
    effectiveSignals,
    incidents,
    corridorDelays,
    hasDiversion,
    activeDiversion,
    speedMultiplier
  });
  latestEnvRef.current = {
    effectiveCorridors,
    effectiveSignals,
    incidents,
    corridorDelays,
    hasDiversion,
    activeDiversion,
    speedMultiplier
  };

  const [vehicles, setVehicles] = useState([]);

  useEffect(() => {
    if (!enabled) return undefined;

    const stepTick = () => {
      const env = latestEnvRef.current;
      const delayMap = new Map((env.corridorDelays || []).map(d => [d.corridor, d.current_kmh]));
      const divLat = env.activeDiversion?.incident_lat;
      const divLng = env.activeDiversion?.incident_lng;

      // Only corridors passing near the crash zone divert onto the active OSM bypass
      const nearCorridorMask = env.effectiveCorridors.map((corr) =>
        env.hasDiversion ? corridorPassesNearPoint(corr.polyline, divLat, divLng, 1.45) : false
      );

      vehiclesRef.current = vehiclesRef.current.map((v) => {
        const cIdx = v.corridorIdx % env.effectiveCorridors.length;
        const corr = env.effectiveCorridors[cIdx];
        if (!corr?.polyline || corr.polyline.length < 2) return v;

        const useDivert = Boolean(env.hasDiversion && nearCorridorMask[cIdx] && v.divertEligible);
        const line = useDivert ? env.activeDiversion.polyline : corr.polyline;
        const axis = corr.axis || 'NS';

        const [rawLat, rawLng] = interpolatePolyline(line, v.t);
        const lat = rawLat + (axis === 'EW' ? v.laneOffset : 0);
        const lng = rawLng + (axis === 'NS' ? v.laneOffset : 0);

        let targetSpeed = Number(delayMap.get(corr.name) || corr.base_speed_kmh || 42);
        let status = useDivert ? 'DIVERTED' : 'FREE_FLOW';

        if (!useDivert && env.incidents.length > 0) {
          for (const inc of env.incidents) {
            const dKm = approxDistKm(lat, lng, inc.lat, inc.lng);
            if (dKm < 0.55) {
              targetSpeed = Math.max(6, Math.round(targetSpeed * (0.18 + 0.35 * (dKm / 0.55))));
              status = 'CONGESTED';
              break;
            }
          }
        }

        if (!useDivert && status !== 'CONGESTED') {
          for (const sig of env.effectiveSignals) {
            const dSigKm = approxDistKm(lat, lng, sig.lat, sig.lng);
            if (dSigKm < 0.25) {
              const axisLight = axis === 'NS' ? sig.ns_light : sig.ew_light;
              if (axisLight === 'RED') {
                targetSpeed = 0;
                status = 'SIGNAL_RED';
              }
              break;
            }
          }
        }

        const dtFactor = (targetSpeed / 45.0) * 0.0082 * Math.max(1, env.speedMultiplier);
        let nextT = v.t + v.dir * dtFactor;
        let nextDir = v.dir;
        if (nextT >= 1.0) {
          nextT = 1.0;
          nextDir = -1;
        } else if (nextT <= 0.0) {
          nextT = 0.0;
          nextDir = 1;
        }

        return {
          ...v,
          t: nextT,
          dir: nextDir,
          lat,
          lng,
          corridorName: useDivert ? `Bypass (${env.activeDiversion.road || 'Diversion'})` : corr.name,
          speedKmh: Math.round(targetSpeed),
          status
        };
      });

      setVehicles([...vehiclesRef.current]);
    };

    stepTick();
    const timer = setInterval(stepTick, 140);
    return () => clearInterval(timer);
  }, [enabled, corridorCount]);

  const stats = useMemo(() => {
    const out = { total: vehicles.length, freeFlow: 0, signalRed: 0, congested: 0, diverted: 0 };
    vehicles.forEach((v) => {
      if (v.status === 'CONGESTED') out.congested += 1;
      else if (v.status === 'SIGNAL_RED') out.signalRed += 1;
      else if (v.status === 'DIVERTED') out.diverted += 1;
      else out.freeFlow += 1;
    });
    return out;
  }, [vehicles]);

  return { vehicles, stats, effectiveCorridors, effectiveSignals };
};
