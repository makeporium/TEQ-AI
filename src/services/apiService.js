/**
 * API Service for TEQ CityPulse
 * Provides REST calls to the FastAPI backend.
 */

const API_BASE = window.location.origin;

export const apiService = {
  // Check backend health
  async checkHealth() {
    try {
      const res = await fetch(`${API_BASE}/api/health`);
      return await res.json();
    } catch (err) {
      console.warn('Backend offline, using fallback:', err);
      return null;
    }
  },

  // Fetch recent incidents
  async getIncidents() {
    try {
      const res = await fetch(`${API_BASE}/api/incidents`);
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
      const res = await fetch(`${API_BASE}/api/events`);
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
      const res = await fetch(`${API_BASE}/api/dispatch`, {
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
      const res = await fetch(`${API_BASE}/api/stream-metrics`);
      const data = await res.json();
      return data.metrics || null;
    } catch (err) {
      return null;
    }
  },

  // Fetch topic payload for Kafka Inspector
  async getKafkaPayload(topic) {
    try {
      const res = await fetch(`${API_BASE}/api/kafka/latest-payload?topic=${encodeURIComponent(topic)}`);
      return await res.json();
    } catch (err) {
      return null;
    }
  },

  // Fetch real-time Delhi weather from Open-Meteo
  async getCurrentWeather() {
    try {
      const res = await fetch(`${API_BASE}/api/weather/current`);
      return await res.json();
    } catch (err) {
      return null;
    }
  },

  // Fetch persistent incidents from SQLite
  async getIncidentHistory(limit = 50) {
    try {
      const res = await fetch(`${API_BASE}/api/incidents/history?limit=${limit}`);
      return await res.json();
    } catch (err) {
      return null;
    }
  }
};
