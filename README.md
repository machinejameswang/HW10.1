# HW10.1: Taiwan Regional Weather Forecast Dashboard

A complete Python application to fetch, aggregate, and visualize Taiwan's 7-day weather forecasts for the 6 agricultural regions using the Central Weather Administration (CWA) Open Data API, presenting them in an interactive Streamlit dashboard featuring a Folium map.

## Project Structure
```text
HW10.1/
├── .venv/                      # Python virtual environment
├── app.py                      # Main Streamlit dashboard application
├── crawler.py                  # CWA API data fetching and aggregation engine
├── requirements.txt            # Python package dependencies
├── weather_data.csv            # Generated aggregated CSV forecast data
├── F-D0047-091.json            # Local fallback backup data
├── O-A0001-001.json            # Local observation reference data
└── README.md                   # Project documentation (this file)
```

## Features
- **Split Left-Right Layout**:
  - **Left Side**: Map interface containing two tabs:
    - `🌡️ Temperature Circle Markers (Folium)`: Interactive regional forecast circle markers.
    - `💨 Animated Wind flow (Windy Embed)`: Embedded animated wind stream map of Taiwan (free iframe, no token required).
  - **Right Side**: A styled tabular view showing minimum, maximum, and average temperatures for the selected date.
- **Interactivity**:
  - **Date Selector**: Dynamic dropdown selector at the top that filters the map and table in real-time.
  - **Map Markers**: Circle markers color-coded based on average temperature (blue < 20°C, green 20-25°C, yellow 25-30°C, red > 30°C).
  - **Popups**: Detailed popups for each region showing exact temperature metrics.
  - **Live Synchronization**: "Sync Live Data Now" button in the sidebar to manually request fresh API data.
- **7-Day Trend Visualization**: A line chart showing the 7-day temperature forecast trend for the selected region.
- **Robust Hybrid Strategy**:
  1. **Primary**: Fetches live forecasts from **Open-Meteo API** (Free, no token required).
  2. **Fallback 1**: Fetches CWA `F-A0010-001` (agricultural forecast) API if the `.env` token is configured.
  3. **Fallback 2**: Fetches CWA `F-D0047-091` (county weekly forecast) live API and aggregates county-level metrics.
  4. **Fallback 3**: Loads the local `F-D0047-091.json` backup data if the network is completely offline.
- **Database Storage (SQLite3)**: The aggregated forecast records are stored and cached in a local SQLite database `weather_data.db` (table `weather_forecasts` with a composite primary key of `date` and `region` to prevent duplicates). The Streamlit app reads directly from this database with a fallback to the CSV file.
- **SSL Bypass**: Built-in support to bypass CWA API SSL certificate verification issues (`verify=False`).

## Region Center Coordinates
- **北部地區 (Northern)**: `24.85, 121.25`
- **中部地區 (Central)**: `23.95, 120.80`
- **南部地區 (Southern)**: `22.80, 120.45`
- **東北部地區 (Northeastern)**: `24.60, 121.60`
- **東部地區 (Eastern)**: `23.80, 121.40`
- **東南部地區 (Southeastern)**: `22.75, 121.00`

---

## Setup & Running Instructions

### 1. Prerequisite
Ensure you have Python 3.10+ installed on your computer.

### 2. Set Up Virtual Environment (Automated)
If you are setting it up from scratch, execute:
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Windows (cmd):
.\.venv\Scripts\activate.bat
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Run the Crawler
The crawler generates `weather_data.csv` by querying the CWA Open Data API (or falling back to local files):
```bash
python crawler.py
```

### 4. Run the Streamlit Dashboard
Launch the dashboard locally:
```bash
streamlit run app.py
```
After execution, open `http://localhost:8501` in your browser.
