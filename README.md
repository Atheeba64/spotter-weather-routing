# Spotter Weather Routing

A full-stack, weather-aware truck routing application that compares multiple driving routes, scores weather risk along each route based on ETA-matched forecasts and vehicle load weight, and visualizes everything on an interactive map with a 48-hour risk heatmap.

## Features

- **Multi-Route Analysis & Ranking:** Fetches primary and alternative routes and ranks them by weather risk exposure, highlighting the safest **Recommended** route.
- **ETA-Matched Weather Sampling:** Samples checkpoints along each route at selectable intervals (**10, 25, or 50 miles**) and evaluates weather conditions at the estimated arrival time (ETA) for each point.
- **Load-Weight Risk Scoring:** Classifies each checkpoint into five risk levels (**Low, Moderate, High, Severe, No Travel**) based on wind speed, rain, and snow intensity, adjusted for truck load weight (0–80,000 lbs).
- **Interactive Map UI:**
  - Clickable route polylines and sidebar route cards for instant comparison
  - Color-coded checkpoint markers with detailed popups (Mile, ETA, Wind, Rain, Snow, Risk Reason)
  - 0–48 hour interactive **Heatmap** layer with toggle and time slider
  - Risk level legend

## Tech Stack

- **Backend:** Django (Python)
- **Frontend:** React, Vite, Leaflet, React-Leaflet, `leaflet.heat`, Lucide Icons
- **External APIs:**
  - [Nominatim](https://nominatim.openstreetmap.org/) — geocoding origin/destination locations
  - [OSRM](https://project-osrm.org/) — multi-route driving geometry, distance, and duration
  - [Open-Meteo](https://open-meteo.com/) — 48-hour hourly weather forecast (wind, rain, snow)

## Project Structure

```text
spotter-weather-routing/
├── backend/
│   ├── config/          # Django project settings and URL routing
│   ├── routing/         # Route analysis models, views, and risk-scoring services
│   └── manage.py
├── frontend/
│   ├── src/
│   │   ├── App.jsx      # Main UI, route controls, Leaflet map, and heatmap layer
│   │   └── index.css    # Layout and dark-theme styling
│   └── package.json
├── .gitignore
└── README.md