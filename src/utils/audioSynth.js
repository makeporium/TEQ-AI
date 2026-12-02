/**
 * Lightweight Web Audio API synthesizer to sonify CityPulse Kafka `audio-events` telemetry
 * (`SIM_URBAN_FLOW`, `SIM_SIREN_WAIL`, `SIM_CRASH_DECEL`) directly in the browser.
 */

let sharedCtx = null;

const getAudioContext = () => {
  if (typeof window === 'undefined') return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!sharedCtx) sharedCtx = new Ctx();
  if (sharedCtx.state === 'suspended') {
    sharedCtx.resume().catch(() => {});
  }
  return sharedCtx;
};

export const playAcousticTelemetry = (signature, peakDb = 68, peakFreqHz = 520) => {
  const ctx = getAudioContext();
  if (!ctx) return;

  const now = ctx.currentTime;
  const volScale = Math.min(0.35, Math.max(0.04, (Number(peakDb || 68) - 55) / 110));

  if (signature === 'SIM_CRASH_DECEL') {
    // High-pitched tire screech sweep followed by filtered impact noise burst
    const osc = ctx.createOscillator();
    const oscGain = ctx.createGain();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(Math.max(1200, peakFreqHz || 2450), now);
    osc.frequency.exponentialRampToValueAtTime(380, now + 0.35);
    oscGain.gain.setValueAtTime(volScale * 0.65, now);
    oscGain.gain.exponentialRampToValueAtTime(0.001, now + 0.38);
    osc.connect(oscGain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.4);

    // Filtered noise thud
    const bufSize = Math.floor(ctx.sampleRate * 0.28);
    const buffer = ctx.createBuffer(1, bufSize, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufSize; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (ctx.sampleRate * 0.08));
    }
    const noise = ctx.createBufferSource();
    noise.buffer = buffer;
    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(420, now + 0.16);
    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(volScale * 1.1, now + 0.16);
    noise.connect(filter).connect(nGain).connect(ctx.destination);
    noise.start(now + 0.16);
    return;
  }

  if (signature === 'SIM_SIREN_WAIL') {
    // Two-tone oscillating ambulance siren wail (~750 - 1180 Hz)
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    const highFreq = Math.min(1450, Math.max(850, peakFreqHz || 1180));
    osc.frequency.setValueAtTime(720, now);
    osc.frequency.linearRampToValueAtTime(highFreq, now + 0.35);
    osc.frequency.linearRampToValueAtTime(720, now + 0.72);
    gain.gain.setValueAtTime(0.01, now);
    gain.gain.linearRampToValueAtTime(volScale * 0.7, now + 0.05);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.76);
    osc.connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.78);
    return;
  }

  // SIM_URBAN_FLOW: Subtle soft road hum pulse
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'sine';
  osc.frequency.setValueAtTime(Math.max(120, Math.min(320, (peakFreqHz || 520) * 0.35)), now);
  gain.gain.setValueAtTime(0.005, now);
  gain.gain.linearRampToValueAtTime(volScale * 0.25, now + 0.1);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.45);
  osc.connect(gain).connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.48);
};
