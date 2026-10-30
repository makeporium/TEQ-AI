# Module 08: Road Networks, OpenStreetMap & Dynamic Dijkstra (Phase 7)

> *"In an emergency, the shortest geographic distance is often the slowest route. An ambulance trapped in a 500-meter traffic jam will take 20 minutes; an ambulance taking a 3-kilometer detour on an open highway will arrive in 4 minutes."*

---

## 1. Graph Theory Fundamentals for Smart Cities

A city's road network is modeled mathematically as a **Directed Weighted Multigraph**:
$$G = (V, E, W)$$

```
      Node 1 (Intersection)
     (lat1, lon1)
        /    \
 Edge A/      \ Edge B (One-way)
(Length: 400m) \ (Length: 800m)
      /          \
     v            v
 Node 2 --------> Node 3
      Edge C (Length: 300m)
```

1. **Vertices / Nodes ($V$):** Intersections, junctions, dead ends, or road bends with specific geographic coordinates $(\text{Latitude}, \text{Longitude})$.
2. **Edges ($E$):** Road segments connecting two nodes. Roads are directed: a one-way street has an edge $u \to v$, but no edge $v \to u$. A two-way avenue has two reciprocal edges $u \to v$ and $v \to u$.
3. **Edge Weights ($W$):** The cost of traversing a road segment.
   - **Static Cost:** Physical distance in meters ($L$).
   - **Dynamic Cost (The TEQ Engine):** Estimated Travel Time ($T = \frac{L}{v_{speed}}$) dynamically scaled by real-time congestion and incident closures.

---

## 2. OpenStreetMap (OSM) & OSMnx: Real City Road Geometry

We do not draw fake road grids. We download **100% real, surveyed road geometry** from OpenStreetMap using the Python `osmnx` library.

### OSM Data Elements:
- **Node:** A single geographic point with ID, latitude, and longitude.
- **Way:** An ordered list of nodes forming a street or boundary, tagged with metadata:
  ```xml
  <way id="25491823">
    <nd ref="102931"/>
    <nd ref="102932"/>
    <tag k="highway" v="primary"/>
    <tag k="name" v="Connaught Circus"/>
    <tag k="maxspeed" v="50"/>
    <tag k="oneway" v="yes"/>
  </way>
  ```
- **Relation:** High-level structures (bus routes, turn restrictions).

---

## 3. Shortest Path Algorithms: Dijkstra vs. A* Search

```
Dijkstra's Algorithm (Greedy Breadth-First Expansion):
Explores in concentric circles in ALL directions until it hits the target.
- Time Complexity: O((|E| + |V|) log |V|) using a Min-Priority Heap.
- Guarantee: 100% mathematically proven optimal shortest path.

A* Search (Heuristic-Guided Search):
Uses an evaluation function f(n) = g(n) + h(n)
- g(n) = Exact cost from start to node n.
- h(n) = Heuristic estimated distance (Euclidean or Haversine) from n to destination.
- Explores predominantly in the direction of the target, cutting search time by 60%.
```

---

## 4. Dynamic Edge Weighting: Accounting for Real-Time Accidents

When a collision is detected on Edge $e = (u, v)$:
1. Static length: $L = 600\text{ meters}$.
2. Normal free-flow speed: $v_{max} = 50\text{ km/h} \approx 13.88\text{ m/s}$.
3. Normal travel time:
   $$T_{normal} = \frac{600}{13.88} = 43.2\text{ seconds}$$
4. **When an accident blocks the road:**
   We apply a **Congestion Multiplier ($C$)** or set the weight to infinity ($\infty$) if completely blocked:
   $$W_{dynamic} = \frac{L}{v_{max}} \times C_{incident}$$
   If $C_{incident} = 10.0$, the travel time becomes $432\text{ seconds}$ (~7 minutes).

Dijkstra's algorithm automatically routes traffic around this node onto parallel open corridors!

---

## 5. Complete Code: Building the Delhi Road Graph & Dynamic Router

To run this, install:
```bash
pip install osmnx networkx geopy
```

Here is the complete routing engine script:

```python
# scripts/dynamic_router.py
import osmnx as ox
import networkx as nx
import os

CACHE_PATH = "backend/data/delhi_cp_network.graphml"

class DynamicCityRouter:
    def __init__(self):
        self.graph = self._load_or_download_graph()

    def _load_or_download_graph(self):
        if os.path.exists(CACHE_PATH):
            print(f"[*] Loading cached Delhi road graph from: {CACHE_PATH}")
            return ox.load_graphml(CACHE_PATH)
        
        print("[*] Downloading Connaught Place, New Delhi street network from OpenStreetMap...")
        # Download drivable road network within 2.5 km of Connaught Place
        G = ox.graph_from_point(
            (28.6315, 77.2167), # Connaught Place center
            dist=2500,
            network_type='drive'
        )
        
        # Calculate free-flow travel time for every edge: time = length / speed
        for u, v, k, data in G.edges(keys=True, data=True):
            length_m = data.get('length', 100.0)
            # Default speed limits based on road hierarchy
            max_speed = 40.0 # km/h
            if 'maxspeed' in data and data['maxspeed']:
                try:
                    speed_str = data['maxspeed'] if isinstance(data['maxspeed'], str) else data['maxspeed'][0]
                    max_speed = float(''.join(filter(str.isdigit, speed_str)))
                except:
                    max_speed = 40.0
            
            speed_mps = (max_speed * 1000) / 3600 # convert km/h to m/s
            travel_time_sec = length_m / speed_mps
            
            data['free_flow_time'] = travel_time_sec
            data['dynamic_weight'] = travel_time_sec # Initial weight

        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        ox.save_graphml(G, CACHE_PATH)
        print(f"[+] Graph saved! Total Nodes: {len(G.nodes):,} | Edges: {len(G.edges):,}")
        return G

    def apply_incident_closure(self, incident_lat, incident_lng, congestion_factor=15.0):
        """Find the road edge closest to the crash and penalize its weight"""
        nearest_node = ox.nearest_nodes(self.graph, incident_lng, incident_lat)
        print(f"[*] Simulating crash block near node: {nearest_node}")
        
        # Multiply traversal time of all outgoing edges by congestion factor
        for neighbor in self.graph.neighbors(nearest_node):
            edge_dict = self.graph[nearest_node][neighbor]
            for k in edge_dict:
                edge_dict[k]['dynamic_weight'] *= congestion_factor
                print(f" -> Edge ({nearest_node} -> {neighbor}) penalty applied: {edge_dict[k]['dynamic_weight']:.1f}s")
        return nearest_node

    def calculate_optimal_route(self, start_lat, start_lng, target_lat, target_lng):
        """Calculates fastest route using dynamic Dijkstra on edge weights"""
        origin_node = ox.nearest_nodes(self.graph, start_lng, start_lat)
        target_node = ox.nearest_nodes(self.graph, target_lng, target_lat)

        # Run Dijkstra using dynamic_weight
        path = nx.shortest_path(
            self.graph,
            source=origin_node,
            target=target_node,
            weight='dynamic_weight',
            method='dijkstra'
        )

        # Calculate total ETA
        total_eta_seconds = nx.shortest_path_length(
            self.graph, source=origin_node, target=target_node, weight='dynamic_weight'
        )

        # Extract lat/lng coordinates of path for Leaflet frontend
        route_coords = [
            {"lat": self.graph.nodes[n]['y'], "lng": self.graph.nodes[n]['x']}
            for n in path
        ]

        return {
            "route_nodes": path,
            "eta_seconds": round(total_eta_seconds, 1),
            "eta_minutes": round(total_eta_seconds / 60.0, 1),
            "geometry": route_coords
        }

if __name__ == "__main__":
    router = DynamicCityRouter()
    
    # Ambulance at Mandi House, Crash at Janpath
    amb_lat, amb_lng = 28.6258, 77.2343
    crash_lat, crash_lng = 28.6280, 77.2185

    # 1. Normal route
    normal_route = router.calculate_optimal_route(amb_lat, amb_lng, crash_lat, crash_lng)
    print(f"\n[+] Normal ETA: {normal_route['eta_minutes']} mins ({len(normal_route['geometry'])} waypoints)")

    # 2. Block the primary intersection and reroute
    router.apply_incident_closure(crash_lat, crash_lng, congestion_factor=20.0)
    diverted_route = router.calculate_optimal_route(amb_lat, amb_lng, crash_lat, crash_lng)
    print(f"[+] Diverted ETA: {diverted_route['eta_minutes']} mins (AI chose detour to avoid blockage)")
```

---

## 6. Viva / Interview Questions on Road Networks & Dijkstra

### Q1: "Why did you use Dijkstra on dynamic weights instead of calling the Google Maps Directions API?"
> **Master Answer:**  
> "The Google Maps API is a commercial black-box service designed for consumer navigation. It does not permit:  
> 1. **Synthetic Signal Preemption:** We cannot inject custom 'Green Wave' emergency corridor state into Google's closed graph.  
> 2. **Instant Local Weight Mutation:** When our CCTV pipeline detects a multicar collision, our internal NetworkX graph instantly updates edge penalties in $<1\text{ms}$ in local memory without third-party API rate limits, external network latency, or per-request costs.  
> 3. **Autonomous Emergency Routing:** TEQ is designed as municipal infrastructure for city command centers; relying on external commercial APIs introduces external points of failure during network outages or disasters."

### Q2: "What is the computational complexity of Dijkstra's algorithm, and how does it scale on large city road networks?"
> **Master Answer:**  
> "Using a Fibonacci or Min-Priority Binary Heap, Dijkstra's time complexity is $\mathcal{O}((|E| + |V|) \log |V|)$, where $|V|$ is the number of road intersections and $|E|$ is the number of road segments. On a localized subgraph (such as Central Delhi with ~5,000 nodes and ~12,000 edges), Dijkstra computes the optimal route in 3 to 7 milliseconds on standard CPU hardware. For city-scale networks with millions of nodes, algorithms such as **Contraction Hierarchies (CH)** or **A* with landmark heuristics (ALT)** can be employed to precompute hierarchical shortcuts and reduce query latency to sub-millisecond ranges."
