/**
 * API Service for TEQ CityPulse
 * Provides REST calls to the FastAPI backend.
 */

// Leave this empty in development so Vite's /api proxy is used. Set
// VITE_API_BASE_URL for a separately deployed backend, for example
// https://api.example.edu. This avoids hard-coding localhost in UI components.
export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

const request = (path, options) => fetch(`${API_BASE}${path}`, options);

export const apiService = {
  // Check backend health
  async checkHealth() {
    try {
      const res = await request('/api/health');
      return await res.json();
    } catch (err) {
      console.warn('Backend offline, using fallback:', err);
      return null;
    }
  },

  // Fetch recent incidents
  async getIncidents() {
    try {
      const res = await request('/api/incidents');
      const data = await res.json();
      return data.data || [];
    } catch (err) {
      console.warn('Error fetching incidents:', err);
      return null;
    }
  },

  // Fetch recent event log items
  async getEvents() {
    try {
      const res = await request('/api/events');
      const data = await res.json();
      return data.data || [];
    } catch (err) {
      console.warn('Error fetching events:', err);
      return null;
    }
  },

  // Dispatch ambulance via Dijkstra algorithm on Delhi road graph
  async dispatchAmbulance(ambulanceId, incidentId, destLat, destLng) {
    try {
      const res = await request('/api/dispatch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ambulance_id: ambulanceId,
          incident_id: incidentId,
          dest_lat: destLat,
          dest_lng: destLng
        })
      });
      return await res.json();
    } catch (err) {
      console.warn('Error dispatching ambulance:', err);
      return null;
    }
  },

  // Fetch live stream metrics
  async getStreamMetrics() {
    try {
      const res = await request('/api/stream-metrics');
      const data = await res.json();
      return data.metrics || null;
    } catch {
      return null;
    }
  },

  // Fetch topic payload for Kafka Inspector
  async getKafkaPayload(topic) {
    try {
      const res = await request(`/api/kafka/latest-payload?topic=${encodeURIComponent(topic)}`);
      return await res.json();
    } catch {
      return null;
    }
  },

  // Fetch real-time Delhi weather from Open-Meteo
  async getCurrentWeather() {
    try {
      const res = await request('/api/weather/current');
      return await res.json();
    } catch {
      return null;
    }
  },

  // Fetch persistent incidents from SQLite
  async getIncidentHistory(limit = 50) {
    try {
      const res = await request(`/api/incidents/history?limit=${limit}`);
      return await res.json();
    } catch {
      return null;
    }
  },

  async getCctvVideos() {
    const res = await request('/api/cctv/videos');
    return await res.json();
  },

  async switchCctvVideo(videoName) {
    const res = await request('/api/cctv/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_name: videoName })
    });
    return await res.json();
  },

  async controlCctvPlayback(payload) {
    const res = await request('/api/cctv/control', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    return await res.json();
  },

  async getCctvCurrent() {
    try {
      const res = await request('/api/cctv/current');
      return await res.json();
    } catch {
      return null;
    }
  },

  async triggerDiversion(incidentId = null) {
    try {
      const res = await request('/api/diversion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ incident_id: incidentId })
      });
      return await res.json();
    } catch {
      return null;
    }
  },

  async notifyHospital(incidentId, hospitalName = 'AIIMS Trauma Centre') {
    try {
      const res = await request(`/api/incidents/${encodeURIComponent(incidentId)}/notify-hospital`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ hospital_name: hospitalName })
      });
      return await res.json();
    } catch {
      return null;
    }
  },

  async getIntersectionState() {
    try {
      const res = await request('/api/intersection/state');
      return await res.json();
    } catch {
      return null;
    }
  },

  async getFullStreamStatus() {
    try {
      const res = await request('/api/stream-metrics');
      return await res.json();
    } catch {
      return null;
    }
  },

  async reportCitizenIncident(payload) {
    const res = await request('/api/incidents/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    return await res.json();
  },

  async controlDemo(payload) {
    try {
      const res = await request('/api/demo/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      return await res.json();
    } catch {
      return null;
    }
  }
};
