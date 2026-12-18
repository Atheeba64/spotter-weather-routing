import { useState, useEffect, useRef } from "react";
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Popup,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

window.L = L;

const API_URL = "https://spotter-weather-routing-12et.onrender.com/api/routes/analyze/";
function HeatmapLayer({ points }) {
  const map = useMap();
  const heatRef = useRef(null);

  useEffect(() => {
    let active = true;
    import("leaflet.heat").then(() => {
      if (!active) return;
      const heatFn = L.heatLayer || window.L?.heatLayer;
      if (!heatFn) return;
      if (!heatRef.current) {
        heatRef.current = heatFn(points || [], {
          radius: 32,
          blur: 24,
          maxZoom: 10,
          max: 1.0,
          gradient: {
            0.2: "#22c55e",
            0.4: "#eab308",
            0.6: "#f97316",
            0.8: "#ef4444",
            1.0: "#7e22ce",
          },
        }).addTo(map);
      } else {
        heatRef.current.setLatLngs(points || []);
      }
    });
    return () => {
      active = false;
    };
  }, [points, map]);

  useEffect(() => {
    return () => {
      if (heatRef.current) {
        map.removeLayer(heatRef.current);
        heatRef.current = null;
      }
    };
  }, [map]);

  return null;
}

function FitBounds({ route }) {
  const map = useMap();
  useEffect(() => {
    if (route?.geometry?.length) {
      map.fitBounds(route.geometry, { padding: [40, 40] });
    }
  }, [route, map]);
  return null;
}

export default function App() {
  const defaultDep = new Date().toISOString().slice(0, 16);
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Denver, CO");
  const [departureTime, setDepartureTime] = useState(defaultDep);
  const [loadWeight, setLoadWeight] = useState(42000);
  const [sampleInterval, setSampleInterval] = useState(25);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [hourIndex, setHourIndex] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);

  const handleAnalyze = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin,
          destination,
          departure_time: departureTime,
          load_weight: Number(loadWeight),
          sample_interval: Number(sampleInterval),
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Failed to analyze routes.");
      setData(json);
      setSelectedRouteId(json.routes[0]?.id ?? null);
      setHourIndex(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const selectedRoute =
    data?.routes?.find((r) => r.id === selectedRouteId) || data?.routes?.[0];
  const currentHeatPoints = showHeatmap
    ? data?.heatmap_frames?.[hourIndex] || []
    : [];

  return (
    <div className="app">
      <aside className="sidebar">
        <div>
          <h1>Spotter Weather Routing</h1>
          <p className="subtitle">Weather-aware truck route recommender</p>
        </div>

        <form className="form-grid" onSubmit={handleAnalyze}>
          <label>
            Origin
            <input value={origin} onChange={(e) => setOrigin(e.target.value)} required />
          </label>
          <label>
            Destination
            <input
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              required
            />
          </label>
          <label>
            Departure Date/Time (UTC)
            <input
              type="datetime-local"
              value={departureTime}
              onChange={(e) => setDepartureTime(e.target.value)}
              required
            />
          </label>
          <label>
            Load Weight (lbs)
            <input
              type="number"
              min="0"
              max="80000"
              value={loadWeight}
              onChange={(e) => setLoadWeight(e.target.value)}
              required
            />
          </label>
          <label>
            Weather Sampling Interval
            <select
              value={sampleInterval}
              onChange={(e) => setSampleInterval(e.target.value)}
            >
              <option value={10}>Every 10 miles</option>
              <option value={25}>Every 25 miles</option>
              <option value={50}>Every 50 miles</option>
            </select>
          </label>
          <button className="analyze-btn" type="submit" disabled={loading}>
            {loading ? "Analyzing Routes..." : "Find Safest Route"}
          </button>
        </form>

        {error && <div className="error-box">{error}</div>}

        {data?.routes && (
          <div className="routes-list">
            {data.routes.map((r) => (
              <div
                key={r.id}
                className={`route-card ${r.id === selectedRoute?.id ? "active" : ""}`}
                onClick={() => setSelectedRouteId(r.id)}
              >
                <div className="route-header">
                  <strong>{r.name}</strong>
                  {r.recommended && <span className="badge">Recommended</span>}
                </div>
                <div className="route-stats">
                  <span>Dist: {r.distance_miles} mi</span>
                  <span>Time: {r.duration_hours} hrs</span>
                  <span>Severe: {r.severe_miles} mi</span>
                  <span>High: {r.high_miles} mi</span>
                  <span>No Travel: {r.no_travel_miles} mi</span>
                  <span>Avg Risk: {r.avg_risk} / 5</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </aside>

      <main className="map-area">
        <MapContainer
          center={[39.8283, -98.5795]}
          zoom={4}
          style={{ height: "100%", width: "100%" }}
        >
          <TileLayer
            attribution="&copy; OpenStreetMap contributors"
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {data?.routes?.map((r) => {
            const isActive = r.id === selectedRoute?.id;
            return (
              <Polyline
                key={r.id}
                positions={r.geometry}
                pathOptions={{
                  color: isActive ? "#38bdf8" : "#64748b",
                  weight: isActive ? 5 : 3,
                  opacity: isActive ? 0.95 : 0.45,
                }}
                eventHandlers={{ click: () => setSelectedRouteId(r.id) }}
              />
            );
          })}

          {selectedRoute?.checkpoints?.map((cp, idx) => (
            <CircleMarker
              key={idx}
              center={[cp.lat, cp.lon]}
              radius={6}
              pathOptions={{
                color: "#0f172a",
                weight: 1,
                fillColor: cp.color,
                fillOpacity: 0.95,
              }}
            >
              <Popup>
                <div style={{ fontSize: "12px", lineHeight: 1.45 }}>
                  <strong>Mile {cp.mile} — {cp.risk}</strong>
                  <br />
                  ETA: {new Date(cp.eta).toUTCString()}
                  <br />
                  Wind: {cp.wind_mph} mph
                  <br />
                  Rain: {cp.rain_in} in/hr
                  <br />
                  Snow: {cp.snow_in} in/hr
                  <br />
                  <em>{cp.reason}</em>
                </div>
              </Popup>
            </CircleMarker>
          ))}

          {showHeatmap && <HeatmapLayer points={currentHeatPoints} />}
          <FitBounds route={selectedRoute} />
        </MapContainer>

        <div className="legend">
          <strong>Risk Levels</strong>
          <div className="legend-item"><span className="dot" style={{ background: "#22c55e" }} /> Low</div>
          <div className="legend-item"><span className="dot" style={{ background: "#eab308" }} /> Moderate</div>
          <div className="legend-item"><span className="dot" style={{ background: "#f97316" }} /> High</div>
          <div className="legend-item"><span className="dot" style={{ background: "#ef4444" }} /> Severe</div>
          <div className="legend-item"><span className="dot" style={{ background: "#7e22ce" }} /> No Travel</div>
        </div>

        {data?.heatmap_frames && (
          <div className="slider-panel">
            <label style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <input
                type="checkbox"
                checked={showHeatmap}
                onChange={(e) => setShowHeatmap(e.target.checked)}
              />
              Heatmap
            </label>
            <input
              type="range"
              min={0}
              max={47}
              value={hourIndex}
              onChange={(e) => setHourIndex(Number(e.target.value))}
            />
            <span style={{ fontSize: "0.8rem", minWidth: "56px" }}>+{hourIndex} hrs</span>
          </div>
        )}
      </main>
    </div>
  );
}