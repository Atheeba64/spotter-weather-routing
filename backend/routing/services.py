import math
from datetime import datetime, timedelta, timezone
import requests
import polyline

RISK_COLORS = {
    "Low": "#22c55e",
    "Moderate": "#eab308",
    "High": "#f97316",
    "Severe": "#ef4444",
    "No Travel": "#7e22ce",
}


def haversine_miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def geocode(place: str):
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "json", "limit": 1},
        headers={"User-Agent": "SpotterWeatherRouting/1.0"},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        raise ValueError(f"Could not geocode location: {place}")
    return float(data[0]["lat"]), float(data[0]["lon"]), data[0]["display_name"]


def fetch_routes(origin_coords, dest_coords):
    o_lat, o_lon = origin_coords
    d_lat, d_lon = dest_coords
    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{o_lon},{o_lat};{d_lon},{d_lat}"
    )
    resp = requests.get(
        url,
        params={"alternatives": "3", "overview": "full", "geometries": "polyline"},
        timeout=20,
    )
    resp.raise_for_status()
    routes = resp.json().get("routes", [])
    if not routes:
        raise ValueError("No routes found between origin and destination.")
    return routes[:3]


def sample_checkpoints(coords, total_distance_m, total_duration_s, dep_dt, interval_miles):
    total_miles = total_distance_m / 1609.344
    checkpoints = []
    cum_miles = 0.0
    next_mark = 0.0

    for i in range(len(coords)):
        lat, lon = coords[i]
        if i > 0:
            prev_lat, prev_lon = coords[i - 1]
            cum_miles += haversine_miles(prev_lat, prev_lon, lat, lon)

        if cum_miles >= next_mark or i == len(coords) - 1:
            frac = min(cum_miles / total_miles, 1.0) if total_miles > 0 else 0.0
            eta = dep_dt + timedelta(seconds=total_duration_s * frac)
            checkpoints.append({
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "mile": round(cum_miles, 1),
                "eta": eta.isoformat(),
                "eta_dt": eta,
            })
            next_mark += interval_miles

    return checkpoints, total_miles


def classify_risk(wind_mph: float, rain_in: float, snow_in: float, load_weight: float):
    def wind_level(w):
        if w >= 55: return 5
        if w >= 45: return 4
        if w >= 35: return 3
        if w >= 25: return 2
        return 1

    def rain_level(r):
        if r > 1.00: return 5
        if r >= 0.50: return 4
        if r >= 0.25: return 3
        if r >= 0.10: return 2
        return 1

    def snow_level(s):
        if s > 3.0: return 5
        if s >= 2.0: return 4
        if s >= 1.0: return 3
        if s >= 0.5: return 2
        return 1

    w_lvl = wind_level(wind_mph)
    r_lvl = rain_level(rain_in)
    s_lvl = snow_level(snow_in)
    level = max(w_lvl, r_lvl, s_lvl)
    reasons = []

    if w_lvl == level and level > 1:
        reasons.append(f"Wind {wind_mph:.1f} mph")
    if r_lvl == level and level > 1:
        reasons.append(f"Rain {rain_in:.2f} in/hr")
    if s_lvl == level and level > 1:
        reasons.append(f"Snow {snow_in:.2f} in/hr")

    if wind_mph >= 55:
        level = 5
        reasons.append("Load rule: >=55 mph wind (No Travel for any load)")
    elif 45 <= wind_mph <= 54 and load_weight > 30000:
        level = max(level, 5)
        reasons.append("Load rule: 45-54 mph wind + >30,000 lb load -> No Travel")
    elif 35 <= wind_mph <= 44 and load_weight > 40000:
        level = max(level, 4)
        reasons.append("Load rule: 35-44 mph wind + >40,000 lb load -> Severe")

    labels = {1: "Low", 2: "Moderate", 3: "High", 4: "Severe", 5: "No Travel"}
    label = labels[level]
    return label, level, "; ".join(reasons) if reasons else "Clear / Low risk"


def fetch_weather_batch(points):
    if not points:
        return []
    lats = ",".join(str(p["lat"]) for p in points)
    lons = ",".join(str(p["lon"]) for p in points)
    resp = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lats,
            "longitude": lons,
            "hourly": "wind_speed_10m,rain,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "forecast_hours": 48,
            "timezone": "UTC",
        },
        timeout=25,
    )
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else [data]


def weather_at_eta(hourly, eta_dt):
    times = hourly.get("time", [])
    if not times:
        return 0.0, 0.0, 0.0
    target = eta_dt.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    target_str = target.strftime("%Y-%m-%dT%H:%M")
    if target_str in times:
        idx = times.index(target_str)
    else:
        parsed = [datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in times]
        idx = min(range(len(parsed)), key=lambda i: abs((parsed[i] - target).total_seconds()))

    wind = float((hourly.get("wind_speed_10m") or [0])[idx] or 0)
    rain = float((hourly.get("rain") or [0])[idx] or 0)
    snow = float((hourly.get("snowfall") or [0])[idx] or 0)
    return wind, rain, snow


def analyze_routes(origin: str, destination: str, departure_time: str, load_weight: float, sample_interval: int):
    dep_dt = datetime.fromisoformat(departure_time.replace("Z", "+00:00"))
    if dep_dt.tzinfo is None:
        dep_dt = dep_dt.replace(tzinfo=timezone.utc)

    o_lat, o_lon, o_name = geocode(origin)
    d_lat, d_lon, d_name = geocode(destination)
    osrm_routes = fetch_routes((o_lat, o_lon), (d_lat, d_lon))

    parsed_routes = []
    all_points = []
    slices = []

    for idx, r in enumerate(osrm_routes):
        coords = polyline.decode(r["geometry"])
        cps, total_miles = sample_checkpoints(
            coords, r["distance"], r["duration"], dep_dt, sample_interval
        )
        start = len(all_points)
        all_points.extend(cps)
        end = len(all_points)
        slices.append((start, end))
        parsed_routes.append({
            "id": idx + 1,
            "name": f"Route {idx + 1}",
            "coords": coords,
            "duration_s": r["duration"],
            "total_miles": round(total_miles, 1),
            "checkpoints": cps,
        })

    weather_results = []
    for i in range(0, len(all_points), 50):
        weather_results.extend(fetch_weather_batch(all_points[i : i + 50]))

    heatmap_frames = [[] for _ in range(48)]
    r0_start, r0_end = slices[0]
    r0_weather = weather_results[r0_start:r0_end]
    r0_cps = parsed_routes[0]["checkpoints"]
    step = max(1, len(r0_cps) // 25)
    for j in range(0, len(r0_cps), step):
        cp = r0_cps[j]
        hourly = r0_weather[j].get("hourly", {})
        winds = hourly.get("wind_speed_10m", [])
        rains = hourly.get("rain", [])
        snows = hourly.get("snowfall", [])
        for h in range(min(48, len(winds))):
            _, lvl, _ = classify_risk(
                float(winds[h] or 0),
                float(rains[h] or 0),
                float(snows[h] or 0),
                load_weight,
            )
            intensity = round(lvl / 5.0, 2)
            heatmap_frames[h].append([cp["lat"], cp["lon"], intensity])

    output_routes = []
    for r, (start, end) in zip(parsed_routes, slices):
        w_slice = weather_results[start:end]
        severe_miles = 0.0
        high_miles = 0.0
        no_travel_miles = 0.0
        risk_scores = []
        enriched_cps = []

        for i, cp in enumerate(r["checkpoints"]):
            wind, rain, snow = weather_at_eta(w_slice[i].get("hourly", {}), cp["eta_dt"])
            label, lvl, reason = classify_risk(wind, rain, snow, load_weight)
            risk_scores.append(lvl)

            seg_miles = cp["mile"] - r["checkpoints"][i - 1]["mile"] if i > 0 else 0.0
            if label == "No Travel":
                no_travel_miles += seg_miles
            elif label == "Severe":
                severe_miles += seg_miles
            elif label == "High":
                high_miles += seg_miles

            enriched_cps.append({
                "lat": cp["lat"],
                "lon": cp["lon"],
                "mile": cp["mile"],
                "eta": cp["eta"],
                "wind_mph": round(wind, 1),
                "rain_in": round(rain, 2),
                "snow_in": round(snow, 2),
                "risk": label,
                "risk_level": lvl,
                "color": RISK_COLORS[label],
                "reason": reason,
            })

        avg_risk = round(sum(risk_scores) / len(risk_scores), 2) if risk_scores else 1.0
        output_routes.append({
            "id": r["id"],
            "name": r["name"],
            "geometry": r["coords"],
            "distance_miles": r["total_miles"],
            "duration_hours": round(r["duration_s"] / 3600, 2),
            "duration_seconds": r["duration_s"],
            "no_travel_miles": round(no_travel_miles, 1),
            "severe_miles": round(severe_miles, 1),
            "high_miles": round(high_miles, 1),
            "avg_risk": avg_risk,
            "checkpoints": enriched_cps,
            "recommended": False,
        })

    ranked = sorted(
        output_routes,
        key=lambda x: (
            x["no_travel_miles"],
            x["severe_miles"],
            x["high_miles"],
            x["avg_risk"],
            x["duration_seconds"],
        ),
    )
    ranked[0]["recommended"] = True

    return {
        "origin": {"lat": o_lat, "lon": o_lon, "name": o_name},
        "destination": {"lat": d_lat, "lon": d_lon, "name": d_name},
        "routes": ranked,
        "heatmap_frames": heatmap_frames,
    }