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
        self._cached_corridor_paths = None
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
                self._annotate_edge_speeds()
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
            self._annotate_edge_speeds()
            print(f"[+] Downloaded and cached Delhi OSM graph: {len(G.nodes)} nodes, {len(G.edges)} edges.")
            return
        except Exception as e:
            print(f"[!] OSMnx network download skipped or unavailable ({e}). Initializing high-precision Delhi arterial graph...")

        self._build_arterial_fallback_graph()

    def _parse_speed_kmh(self, edge_data: dict) -> float:
        """Derive realistic urban speed (km/h) from OSM maxspeed or highway class."""
        if 'speed_kmh' in edge_data:
            try:
                return float(edge_data['speed_kmh'])
            except (TypeError, ValueError):
                pass
        raw_max = edge_data.get('maxspeed')
        if raw_max:
            if isinstance(raw_max, list):
                raw_max = raw_max[0]
            digits = ''.join(ch for ch in str(raw_max) if ch.isdigit() or ch == '.')
            if digits:
                try:
                    val = float(digits)
                    if 10.0 <= val <= 120.0:
                        return val
                except ValueError:
                    pass
        hw = edge_data.get('highway', '')
        if isinstance(hw, list):
            hw = hw[0]
        hw_speeds = {
            'motorway': 65.0,
            'motorway_link': 45.0,
            'trunk': 55.0,
            'trunk_link': 40.0,
            'primary': 48.0,
            'primary_link': 35.0,
            'secondary': 38.0,
            'secondary_link': 30.0,
            'tertiary': 32.0,
            'unclassified': 28.0,
            'residential': 22.0,
            'living_street': 15.0,
        }
        return hw_speeds.get(str(hw), 35.0)

    def _annotate_edge_speeds(self):
        """Cache parsed base speed & midpoint coordinates on edges for fast routing."""
        if not self.graph:
            return
        for u, v, d in self.graph.edges(data=True):
            d['speed_kmh'] = self._parse_speed_kmh(d)
            nu = self.graph.nodes[u]
            nv = self.graph.nodes[v]
            d['_mid_lat'] = 0.5 * (float(nu.get('y', nu.get('lat', 28.6139))) + float(nv.get('y', nv.get('lat', 28.6139))))
            d['_mid_lng'] = 0.5 * (float(nu.get('x', nu.get('lng', 77.2090))) + float(nv.get('x', nv.get('lng', 77.2090))))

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

    def _best_edge_attrs(self, u, v) -> dict:
        """Handles both NetworkX MultiDiGraph (AtlasView {k: attrs}) and DiGraph."""
        raw = self.graph[u][v]
        if self.graph.is_multigraph():
            return min(raw.values(), key=lambda attrs: attrs.get('weight', float('inf')))
        return raw

    def compute_dijkstra_route(
        self, 
        orig_lat: float, 
        orig_lng: float, 
        dest_lat: float, 
        dest_lng: float,
        predicted_speed_kmh: float = 35.0,
        rain_friction_factor: float = 1.0,
        incident_penalty: float = 1.0,
        incident_zones: list = None,
        avoid_zone: dict = None,
        corridor_zones: list = None
    ) -> dict:
        """
        Runs Dijkstra's algorithm to find minimum travel-time path.
        Correctly handles NetworkX MultiDiGraph parallel edges, OSM road speeds,
        localized incident congestion penalties, live corridor traffic speeds, and weather friction.
        """
        start_node = self._find_nearest_node(orig_lat, orig_lng)
        target_node = self._find_nearest_node(dest_lat, dest_lng)
        zones = list(incident_zones or [])
        traffic_zones = list(corridor_zones or [])
        penalized_edges = 0

        # Dynamic edge weight calculation
        for u, v, d in self.graph.edges(data=True):
            base_length = float(d.get('length', 100.0))
            base_speed = float(d.get('speed_kmh', 35.0))
            local_speed = base_speed
            local_penalty = incident_penalty

            mid_lat = d.get('_mid_lat')
            mid_lng = d.get('_mid_lng')
            if mid_lat is None or mid_lng is None:
                nu = self.graph.nodes[u]
                nv = self.graph.nodes[v]
                mid_lat = 0.5 * (float(nu.get('y', nu.get('lat', 28.6139))) + float(nv.get('y', nv.get('lat', 28.6139))))
                mid_lng = 0.5 * (float(nu.get('x', nu.get('lng', 77.2090))) + float(nv.get('x', nv.get('lng', 77.2090))))
                d['_mid_lat'] = mid_lat
                d['_mid_lng'] = mid_lng

            # Apply live observed corridor traffic speed degradation within 650m of congested corridors
            for tz in traffic_zones:
                tz_speed = float(tz.get('current_kmh', base_speed))
                if tz_speed < local_speed:
                    d_lat = (mid_lat - tz.get('lat', 0.0)) * 111.0
                    d_lng = (mid_lng - tz.get('lng', 0.0)) * 97.0
                    dist_km = math.sqrt(d_lat * d_lat + d_lng * d_lng)
                    if dist_km < 0.65:
                        blend = 1.0 - (dist_km / 0.65) * 0.5
                        local_speed = min(local_speed, max(10.0, tz_speed / max(0.5, blend)))

            # Apply corridor forecast congestion & localized penalty near active incident coords (~550m radius)
            for z in zones:
                d_lat = (mid_lat - z.get('lat', 0.0)) * 111.0
                d_lng = (mid_lng - z.get('lng', 0.0)) * 97.0
                dist_km = math.sqrt(d_lat * d_lat + d_lng * d_lng)
                if dist_km < 0.55:
                    prox = 1.0 - (dist_km / 0.55)
                    sev = float(z.get('severity', 3))
                    local_speed = min(local_speed, float(predicted_speed_kmh))
                    local_penalty = max(local_penalty, 1.0 + prox * (sev * 0.75))
                    penalized_edges += 1

            # Civilian diversion mode: strongly penalize the immediate incident block zone so Dijkstra detours around it
            if avoid_zone:
                d_lat = (mid_lat - avoid_zone.get('lat', 0.0)) * 111.0
                d_lng = (mid_lng - avoid_zone.get('lng', 0.0)) * 97.0
                if math.sqrt(d_lat * d_lat + d_lng * d_lng) < 0.45:
                    local_penalty = max(local_penalty, 35.0)
                    penalized_edges += 1

            speed_m_s = max(local_speed * (1000.0 / 3600.0), 2.0)
            d['weight'] = (base_length / speed_m_s) * rain_friction_factor * local_penalty

        try:
            path_nodes = nx.shortest_path(self.graph, source=start_node, target=target_node, weight='weight')
        except nx.NetworkXNoPath:
            path_nodes = [start_node, target_node]

        # Extract polyline and true OSM lengths/travel-times
        polyline = [[round(orig_lat, 5), round(orig_lng, 5)]]
        total_dist = 0.0
        total_time = 0.0

        for i, n in enumerate(path_nodes):
            nd = self.graph.nodes[n]
            n_lat = float(nd.get('y', nd.get('lat', orig_lat)))
            n_lng = float(nd.get('x', nd.get('lng', orig_lng)))
            polyline.append([round(n_lat, 5), round(n_lng, 5)])

            if i > 0:
                prev_n = path_nodes[i - 1]
                if self.graph.has_edge(prev_n, n):
                    edge_data = self._best_edge_attrs(prev_n, n)
                    total_dist += float(edge_data.get('length', 100.0))
                    total_time += float(edge_data.get('weight', 10.0))

        polyline.append([round(dest_lat, 5), round(dest_lng, 5)])

        if total_time == 0.0:
            dist_km = math.sqrt(((orig_lat - dest_lat) * 111.0)**2 + ((orig_lng - dest_lng) * 97.0)**2)
            total_dist = dist_km * 1000.0
            total_time = total_dist / 10.0

        return {
            'polyline': polyline,
            'eta_seconds': int(max(30, round(total_time))),
            'eta_minutes': round(total_time / 60.0, 1),
            'distance_meters': int(round(total_dist)),
            'nodes_traversed': len(path_nodes),
            'penalized_edges': penalized_edges
        }

    def compute_diversion_corridor(self, incident_lat: float, incident_lng: float, predicted_speed_kmh: float = 20.0) -> dict:
        """
        Computes a genuine alternate road bypass corridor around an incident point
        using OSM Dijkstra with heavy block penalties around the collision site.
        """
        # Pick upstream entry and downstream exit points (~1.1 km N/W and S/E of incident)
        entry_lat, entry_lng = incident_lat + 0.0085, incident_lng - 0.0085
        exit_lat, exit_lng = incident_lat - 0.0085, incident_lng + 0.0085
        route = self.compute_dijkstra_route(
            entry_lat, entry_lng, exit_lat, exit_lng,
            predicted_speed_kmh=predicted_speed_kmh,
            avoid_zone={'lat': incident_lat, 'lng': incident_lng}
        )
        return {
            'incident_lat': round(incident_lat, 5),
            'incident_lng': round(incident_lng, 5),
            'entry': [round(entry_lat, 5), round(entry_lng, 5)],
            'exit': [round(exit_lat, 5), round(exit_lng, 5)],
            **route
        }

    def get_corridor_road_paths(self) -> list:
        """Return cached real OSM road polylines across Central Delhi intersections for live traffic animation."""
        if self._cached_corridor_paths is not None:
            return self._cached_corridor_paths

        corridor_specs = [
            {
                'id': 'COR-CP-IG',
                'name': 'Connaught Circle -> Barakhamba -> India Gate',
                'axis': 'NS',
                'base_speed_kmh': 44.0,
                'waypoints': [(28.6315, 77.2167), (28.6295, 77.2285), (28.6129, 77.2295)],
            },
            {
                'id': 'COR-CP-ITO',
                'name': 'Connaught Circle -> Barakhamba -> ITO',
                'axis': 'EW',
                'base_speed_kmh': 42.0,
                'waypoints': [(28.6315, 77.2167), (28.6295, 77.2285), (28.6289, 77.2400)],
            },
            {
                'id': 'COR-ITO-LD',
                'name': 'ITO Junction -> India Gate -> Lodhi Rd',
                'axis': 'NS',
                'base_speed_kmh': 46.0,
                'waypoints': [(28.6289, 77.2400), (28.6129, 77.2295), (28.5890, 77.2210)],
            },
            {
                'id': 'COR-LD-CK',
                'name': 'Lodhi Rd -> Chanakyapuri Corridor',
                'axis': 'EW',
                'base_speed_kmh': 48.0,
                'waypoints': [(28.5890, 77.2210), (28.5990, 77.1950)],
            },
            {
                'id': 'COR-CK-CP',
                'name': 'Chanakyapuri -> RML -> Connaught Circle',
                'axis': 'NS',
                'base_speed_kmh': 43.0,
                'waypoints': [(28.5990, 77.1950), (28.6258, 77.2020), (28.6315, 77.2167)],
            },
            {
                'id': 'COR-IG-AIIMS',
                'name': 'India Gate -> AIIMS Trauma Corridor',
                'axis': 'NS',
                'base_speed_kmh': 47.0,
                'waypoints': [(28.6129, 77.2295), (28.5890, 77.2210), (28.5685, 77.2090)],
            },
            {
                'id': 'COR-PUSA-CP-MH',
                'name': 'Pusa Rd / Karol Bagh -> RML -> CP -> Mandi House',
                'axis': 'EW',
                'base_speed_kmh': 43.0,
                'waypoints': [(28.6380, 77.1910), (28.6258, 77.2020), (28.6315, 77.2167), (28.6258, 77.2345)],
            },
            {
                'id': 'COR-PRAGATI-IG-KHAN',
                'name': 'ITO -> Pragati Maidan -> India Gate -> Khan Market',
                'axis': 'NS',
                'base_speed_kmh': 45.0,
                'waypoints': [(28.6289, 77.2400), (28.6140, 77.2460), (28.6129, 77.2295), (28.6001, 77.2270)],
            },
            {
                'id': 'COR-MOTI-CK-RML',
                'name': 'Moti Bagh -> Chanakyapuri -> Patel Chowk',
                'axis': 'NS',
                'base_speed_kmh': 49.0,
                'waypoints': [(28.5890, 77.1820), (28.5990, 77.1950), (28.6225, 77.2120)],
            },
            {
                'id': 'COR-AIIMS-SE-LD',
                'name': 'AIIMS -> South Extension -> Lodhi Rd -> Khan Market',
                'axis': 'EW',
                'base_speed_kmh': 44.0,
                'waypoints': [(28.5740, 77.2090), (28.5790, 77.2240), (28.5890, 77.2210), (28.6001, 77.2270)],
            },
        ]

        # Ensure base weights exist once before computing corridor polylines
        for _, _, d in self.graph.edges(data=True):
            if 'weight' not in d:
                spd = max(float(d.get('speed_kmh', 35.0)) * (1000.0 / 3600.0), 2.0)
                d['weight'] = float(d.get('length', 100.0)) / spd

        paths = []
        for spec in corridor_specs:
            full_pts = []
            wps = spec['waypoints']
            for idx in range(len(wps) - 1):
                o_lat, o_lng = wps[idx]
                d_lat, d_lng = wps[idx + 1]
                s_node = self._find_nearest_node(o_lat, o_lng)
                t_node = self._find_nearest_node(d_lat, d_lng)
                try:
                    n_ids = nx.shortest_path(self.graph, source=s_node, target=t_node, weight='weight')
                except nx.NetworkXNoPath:
                    n_ids = [s_node, t_node]
                seg_pts = [
                    [
                        round(float(self.graph.nodes[n].get('y', self.graph.nodes[n].get('lat', o_lat))), 5),
                        round(float(self.graph.nodes[n].get('x', self.graph.nodes[n].get('lng', o_lng))), 5),
                    ]
                    for n in n_ids
                ]
                if full_pts and seg_pts:
                    full_pts.extend(seg_pts[1:])
                else:
                    full_pts.extend(seg_pts)
            # Downsample if very dense while preserving endpoints
            if len(full_pts) > 36:
                step = max(1, len(full_pts) // 32)
                sampled = full_pts[::step]
                if sampled[-1] != full_pts[-1]:
                    sampled.append(full_pts[-1])
                full_pts = sampled
            paths.append({
                'id': spec['id'],
                'name': spec['name'],
                'axis': spec['axis'],
                'base_speed_kmh': spec['base_speed_kmh'],
                'polyline': full_pts,
            })

        self._cached_corridor_paths = paths
        return paths


# Global singleton
delhi_router = DelhiGraphRouter()
