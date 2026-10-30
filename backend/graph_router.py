"""
Decision Engine & Dynamic Dijkstra Router
Calculates optimal emergency vehicle routes across Delhi's road network.
Implements:
- OpenStreetMap graph of Delhi (Central & South corridors: AIIMS, Ring Road, CP, Lodhi Rd)
- Dynamic Edge Cost Weighting:
    Weight(edge) = (Length_m / (Speed_kmh * 0.27778)) * FrictionFactor * IncidentPenalty
- Dijkstra Shortest Path finding with coordinates polyline and ETA seconds
"""

import os
import math
import networkx as nx

GRAPH_CACHE_FILE = "data/delhi_osm_graph.graphml"

class DelhiGraphRouter:
    def __init__(self):
        self.graph = None
        self.nodes_dict = {}
        self._initialize_graph()

    def _initialize_graph(self):
        """
        Attempts to load cached OSMnx graph, or download bounding box, or fallback to arterial graph.
        """
        if os.path.exists(GRAPH_CACHE_FILE):
            try:
                import osmnx as ox
                print(f"[*] Loading cached OSM graph from {GRAPH_CACHE_FILE}...")
                self.graph = ox.load_graphml(GRAPH_CACHE_FILE)
                print(f"[+] Loaded OSM graph: {len(self.graph.nodes)} nodes, {len(self.graph.edges)} edges.")
                return
            except Exception as e:
                print(f"[!] Warning: Failed loading cached graphml: {e}")

        # Attempt downloading Central Delhi bounding box
        try:
            import osmnx as ox
            print("[*] Downloading Central Delhi bounding box road network via OSMnx...")
            # North, South, East, West bbox (Connaught Place down to AIIMS / Ring Road)
            # In OSMnx 2.x, bbox parameter is (north, south, east, west) or bbox=(left, bottom, right, top)
            # Let's use graph_from_point with 4000m radius around Central Delhi
            G = ox.graph_from_point((28.6139, 77.2090), dist=4000, network_type='drive')
            self.graph = G
            ox.save_graphml(G, GRAPH_CACHE_FILE)
            print(f"[+] Downloaded and cached Delhi OSM graph: {len(G.nodes)} nodes, {len(G.edges)} edges.")
            return
        except Exception as e:
            print(f"[!] OSMnx network download skipped or unavailable ({e}). Initializing high-precision Delhi arterial graph...")

        self._build_arterial_fallback_graph()

    def _build_arterial_fallback_graph(self):
        """
        Creates a high-precision connected topological graph of Delhi's primary corridors
        (Ring Road, Barakhamba, Connaught Outer Circle, Lodhi Rd, AIIMS, Pusa Rd, Patel Rd).
        """
        G = nx.DiGraph()
        
        # Key Delhi nodes with exact real GPS coordinates
        nodes = {
            'N_CP_OUTER': {'lat': 28.6328, 'lng': 77.2197, 'name': 'Connaught Place Outer Circle'},
            'N_BARAKHAMBA': {'lat': 28.6295, 'lng': 77.2285, 'name': 'Barakhamba Road'},
            'N_MANDI_HOUSE': {'lat': 28.6258, 'lng': 77.2345, 'name': 'Mandi House'},
            'N_INDIA_GATE': {'lat': 28.6129, 'lng': 77.2295, 'name': 'India Gate C-Hexagon'},
            'N_LODHI_RD': {'lat': 28.5890, 'lng': 77.2210, 'name': 'Lodhi Road'},
            'N_AIIMS_FLY': {'lat': 28.5685, 'lng': 77.2090, 'name': 'AIIMS Trauma Centre / Ring Rd'},
            'N_MOOLCHAND': {'lat': 28.5670, 'lng': 77.2340, 'name': 'Moolchand Flyover'},
            'N_LAJPAT_NAGAR': {'lat': 28.5700, 'lng': 77.2450, 'name': 'Lajpat Nagar Ring Rd'},
            'N_SOUTH_EXT': {'lat': 28.5720, 'lng': 77.2180, 'name': 'South Extension Part 1'},
            'N_DHAULA_KUAN': {'lat': 28.5920, 'lng': 77.1620, 'name': 'Dhaula Kuan Interchange'},
            'N_MOTI_BAGH': {'lat': 28.5790, 'lng': 77.1780, 'name': 'Moti Bagh Ring Rd'},
            'N_SAFDARJUNG': {'lat': 28.5730, 'lng': 77.1980, 'name': 'Safdarjung Ring Rd'},
            'N_PATEL_CHOWK': {'lat': 28.6225, 'lng': 77.2120, 'name': 'Patel Chowk'},
            'N_PUSA_RD': {'lat': 28.6430, 'lng': 77.1820, 'name': 'Pusa Road / Karol Bagh'},
            'N_PATEL_NAGAR': {'lat': 28.6520, 'lng': 77.1650, 'name': 'Patel Nagar Metro'}
        }

        for nid, data in nodes.items():
            G.add_node(nid, x=data['lng'], y=data['lat'], name=data['name'])

        # Road segments with realistic free-flow speed (km/h) and length (m)
        edges = [
            ('N_CP_OUTER', 'N_BARAKHAMBA', 1100, 45),
            ('N_BARAKHAMBA', 'N_MANDI_HOUSE', 900, 50),
            ('N_MANDI_HOUSE', 'N_INDIA_GATE', 1400, 55),
            ('N_INDIA_GATE', 'N_LODHI_RD', 2600, 50),
            ('N_LODHI_RD', 'N_AIIMS_FLY', 2400, 45),
            ('N_AIIMS_FLY', 'N_SOUTH_EXT', 1100, 40),
            ('N_SOUTH_EXT', 'N_MOOLCHAND', 1600, 45),
            ('N_MOOLCHAND', 'N_LAJPAT_NAGAR', 1200, 45),
            ('N_DHAULA_KUAN', 'N_MOTI_BAGH', 2100, 60),
            ('N_MOTI_BAGH', 'N_SAFDARJUNG', 2200, 55),
            ('N_SAFDARJUNG', 'N_AIIMS_FLY', 1200, 45),
            ('N_CP_OUTER', 'N_PATEL_CHOWK', 1300, 40),
            ('N_PATEL_CHOWK', 'N_LODHI_RD', 3800, 50),
            ('N_CP_OUTER', 'N_PUSA_RD', 3600, 45),
            ('N_PUSA_RD', 'N_PATEL_NAGAR', 2100, 40),
            ('N_PATEL_NAGAR', 'N_DHAULA_KUAN', 6800, 55),
        ]

        # Bidirectional city roads
        for u, v, dist, speed in edges:
            travel_time = dist / (speed * (1000 / 3600))
            G.add_edge(u, v, length=dist, speed_kmh=speed, weight=travel_time)
            G.add_edge(v, u, length=dist, speed_kmh=speed, weight=travel_time)

        self.graph = G
        print(f"[+] Fallback arterial Delhi graph initialized: {len(G.nodes)} nodes, {len(G.edges)} edges.")

    def _find_nearest_node(self, lat: float, lng: float):
        """
        Finds the closest graph node to a given (lat, lng) coordinate.
        """
        best_node = None
        min_dist_sq = float('inf')

        for node, data in self.graph.nodes(data=True):
            n_lat = data.get('y', data.get('lat', 28.6139))
            n_lng = data.get('x', data.get('lng', 77.2090))
            d_sq = (n_lat - lat) ** 2 + (n_lng - lng) ** 2
            if d_sq < min_dist_sq:
                min_dist_sq = d_sq
                best_node = node

        return best_node

    def compute_dijkstra_route(
        self, 
        orig_lat: float, 
        orig_lng: float, 
        dest_lat: float, 
        dest_lng: float,
        predicted_speed_kmh: float = 35.0,
        rain_friction_factor: float = 1.0,
        incident_penalty: float = 1.0
    ) -> dict:
        """
        Runs Dijkstra's algorithm to find minimum travel-time path.
        Returns:
            polyline: List of [lat, lng] coordinates
            eta_seconds: Estimated arrival time in seconds
            distance_meters: Total path distance
        """
        start_node = self._find_nearest_node(orig_lat, orig_lng)
        target_node = self._find_nearest_node(dest_lat, dest_lng)

        # Dynamic edge weight calculation
        for u, v, d in self.graph.edges(data=True):
            base_length = d.get('length', 1000)
            base_speed = d.get('speed_kmh', 45.0)
            # Factor in real-time LSTM speed prediction
            effective_speed = min(base_speed, predicted_speed_kmh)
            speed_m_s = max(effective_speed * (1000.0 / 3600.0), 2.0)
            
            # Dynamic Weight formula:
            d['weight'] = (base_length / speed_m_s) * rain_friction_factor * incident_penalty

        try:
            path_nodes = nx.shortest_path(self.graph, source=start_node, target=target_node, weight='weight')
        except nx.NetworkXNoPath:
            # Fallback direct path
            path_nodes = [start_node, target_node]

        # Extract polyline
        polyline = [[orig_lat, orig_lng]]
        total_dist = 0.0
        total_time = 0.0

        for i, n in enumerate(path_nodes):
            nd = self.graph.nodes[n]
            n_lat = nd.get('y', nd.get('lat', orig_lat))
            n_lng = nd.get('x', nd.get('lng', orig_lng))
            polyline.append([n_lat, n_lng])

            if i > 0:
                prev_n = path_nodes[i - 1]
                if self.graph.has_edge(prev_n, n):
                    edge_data = self.graph[prev_n][n]
                    total_dist += edge_data.get('length', 1000)
                    total_time += edge_data.get('weight', 60)

        polyline.append([dest_lat, dest_lng])

        if total_time == 0.0:
            # Rough straight-line estimate
            dist_km = math.sqrt((orig_lat - dest_lat)**2 + (orig_lng - dest_lng)**2) * 111.0
            total_dist = dist_km * 1000.0
            total_time = (total_dist / 10.0)

        return {
            'polyline': polyline,
            'eta_seconds': int(max(30, total_time)),
            'eta_minutes': round(total_time / 60.0, 1),
            'distance_meters': int(total_dist),
            'nodes_traversed': len(path_nodes)
        }

# Global singleton
delhi_router = DelhiGraphRouter()
