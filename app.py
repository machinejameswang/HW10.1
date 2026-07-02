import os
import pandas as pd
import streamlit as st
import folium
import sqlite3

# Set page configuration
st.set_page_config(
    page_title="Taiwan 7-Day Regional Weather Forecast",
    layout="wide",
    page_icon="🌤️",
    initial_sidebar_state="expanded"
)

# Custom Premium CSS Styling
st.markdown("""
<style>
    /* Main Background & Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Title Accent */
    .main-title {
        font-size: 2.5rem;
        font-weight: 800;
        background: linear-gradient(135deg, #00c6ff 0%, #0072ff 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    
    /* Subtitle */
    .subtitle {
        font-size: 1.1rem;
        color: #64748b;
        margin-bottom: 2rem;
    }
    
    /* Metric Cards */
    .metric-card {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 1.2rem;
        box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1);
    }
    
    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: #0f172a;
        color: #f8fafc;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 {
        color: #f8fafc;
        font-weight: 600;
    }
    
</style>
""", unsafe_allow_html=True)

# Imports crawler functions
import crawler

# Auto-crawl if data file doesn't exist
csv_path = "weather_data.csv"
db_path = "weather_data.db"
if not os.path.exists(csv_path) and not os.path.exists(db_path):
    with st.spinner("Initializing system and crawling weather data..."):
        crawler.fetch_and_save_data()

# Load Data from SQLite3 database
@st.cache_data(ttl=600)  # cache for 10 minutes
def load_weather_data():
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            df = pd.read_sql_query("SELECT date, region, min_temp, max_temp, avg_temp FROM weather_forecasts", conn)
            conn.close()
            df = df.rename(columns={
                'date': 'Date',
                'region': 'Region',
                'min_temp': 'MinTemp',
                'max_temp': 'MaxTemp',
                'avg_temp': 'AvgTemp'
            })
            df['Date'] = pd.to_datetime(df['Date']).dt.date.astype(str)
            return df
        except Exception as e:
            st.warning(f"Error reading from SQLite database: {e}. Falling back to CSV.")
            
    if os.path.exists(csv_path):
        try:
            df = pd.read_csv(csv_path)
            df['Date'] = pd.to_datetime(df['Date']).dt.date.astype(str)
            return df
        except Exception as e:
            st.error(f"Error reading CSV: {e}")
            
    return None

df_weather = load_weather_data()

# Regional Approximate Coordinates
REGION_COORDS = {
    '北部地區': {'lat': 24.85, 'lon': 121.25},
    '中部地區': {'lat': 23.95, 'lon': 120.80},
    '南部地區': {'lat': 22.80, 'lon': 120.45},
    '東北部地區': {'lat': 24.60, 'lon': 121.60},
    '東部地區': {'lat': 23.80, 'lon': 121.40},
    '東南部地區': {'lat': 22.75, 'lon': 121.00}
}

# Sidebar - Sync Controls
with st.sidebar:
    st.image("https://img.icons8.com/clouds/200/000000/weather.png", width=150)
    st.markdown("### Weather Data Sync")
    st.markdown("Fetch live weather data from open APIs and fallback local systems.")
    
    if st.button("🔄 Sync Live Data Now"):
        with st.spinner("Synchronizing forecasts..."):
            success = crawler.fetch_and_save_data()
            if success:
                st.cache_data.clear()
                st.success("Successfully synchronized weather data!")
                st.rerun()
            else:
                st.error("Failed to sync live data. Kept previous data.")
                
    st.markdown("---")
    st.markdown("### Hybrid Strategy APIs")
    st.markdown("""
    - **Primary API**: Open-Meteo API (Free, no token required)
    - **Secondary API**: CWA F-A0010-001 (Requires token in `.env`)
    - **Fallback API**: CWA F-D0047-091 (County weekly aggregation)
    - **Offline Fallback**: Local `F-D0047-091.json` backup
    """)

# Main Content Layout
st.markdown('<div class="main-title">Taiwan 7-Day Agricultural Weather Forecast</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Interactive dashboard visualizing agricultural regional forecasts using CWA API and Folium.</div>', unsafe_allow_html=True)

if df_weather is not None and not df_weather.empty:
    # Date Selector Dropdown
    dates = sorted(df_weather['Date'].unique())
    selected_date = st.selectbox("📅 Select Date to Filter Forecast:", dates, index=0)
    
    # Filtered Data for Selected Date
    df_selected = df_weather[df_weather['Date'] == selected_date].copy()
    
    # Left-Right Layout Columns
    col_map, col_table = st.columns([3, 2], gap="large")
    
    with col_map:
        st.markdown(f"### 🗺️ Taiwan Interactive Maps ({selected_date})")
        
        # Tab selector for different map overlays
        tab_folium, tab_windy = st.tabs(["🌡️ Temperature Circle Markers (Folium)", "💨 Animated Wind flow (Windy Embed)"])
        
        with tab_folium:
            # Determine average temperature color
            # Blue (<20°C), Green (20-25°C), Yellow (25-30°C), Red (>30°C)
            def get_temp_color(temp):
                if temp < 20:
                    return 'blue'
                elif 20 <= temp < 25:
                    return 'green'
                elif 25 <= temp <= 30:
                    return 'orange' # We use orange/gold to represent yellow on the map for readability
                else:
                    return 'red'
                    
            # Initialize Folium Map
            m = folium.Map(
                location=[23.75, 121.0], 
                zoom_start=7, 
                tiles="CartoDB positron",
                zoom_control=True,
                scrollWheelZoom=False
            )
            
            # Add region markers
            for idx, row in df_selected.iterrows():
                region = row['Region']
                if region in REGION_COORDS:
                    coords = REGION_COORDS[region]
                    avg_t = row['AvgTemp']
                    min_t = row['MinTemp']
                    max_t = row['MaxTemp']
                    color = get_temp_color(avg_t)
                    
                    # Dynamic Popup HTML
                    popup_html = f"""
                    <div style="font-family: 'Outfit', sans-serif; font-size: 13px; width: 180px; padding: 5px;">
                        <h4 style="margin: 0 0 8px 0; color: #0f172a; font-weight: 600; border-bottom: 2px solid {color}; padding-bottom: 4px;">{region}</h4>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr><td style="color: #64748b; padding: 2px 0;">Average:</td><td style="text-align: right; font-weight: 600;">{avg_t} °C</td></tr>
                            <tr><td style="color: #64748b; padding: 2px 0;">Min Temp:</td><td style="text-align: right; font-weight: 600; color: #2563eb;">{min_t} °C</td></tr>
                            <tr><td style="color: #64748b; padding: 2px 0;">Max Temp:</td><td style="text-align: right; font-weight: 600; color: #dc2626;">{max_t} °C</td></tr>
                        </table>
                    </div>
                    """
                    
                    folium.CircleMarker(
                        location=[coords['lat'], coords['lon']],
                        radius=20,
                        popup=folium.Popup(popup_html, max_width=250),
                        tooltip=f"{region}: {avg_t}°C",
                        color=color,
                        fill=True,
                        fill_color=color,
                        fill_opacity=0.6,
                        weight=3
                    ).add_to(m)
                    
            # Render Folium Map in Streamlit with dynamic fallback
            try:
                from streamlit_folium import st_folium
                st_folium(m, height=485, use_container_width=True)
            except Exception:
                # Fallback to standard html render
                st.components.v1.html(m._repr_html_(), height=485)
                
        with tab_windy:
            # Windy Free Map Iframe Embed
            windy_iframe_url = "https://embed.windy.com/embed2.html?lat=23.75&lon=121.0&zoom=7&level=surface&overlay=wind&menu=&message=&marker=&calendar=&pressure=&type=map&location=coordinates&detail=&metricWind=default&metricTemp=default"
            st.components.v1.html(
                f'<iframe src="{windy_iframe_url}" width="100%" height="485" frameborder="0" style="border-radius:12px; border:1px solid rgba(255,255,255,0.1);"></iframe>',
                height=495
            )
            
    with col_table:
        st.markdown(f"### 📊 Region Temperatures ({selected_date})")
        
        # Display styled data table
        styled_df = df_selected[['Region', 'MinTemp', 'MaxTemp', 'AvgTemp']].rename(
            columns={
                'Region': 'Agricultural Region',
                'MinTemp': 'Min Temp (°C)',
                'MaxTemp': 'Max Temp (°C)',
                'AvgTemp': 'Avg Temp (°C)'
            }
        ).reset_index(drop=True)
        
        st.dataframe(
            styled_df.style.background_gradient(cmap='coolwarm', subset=['Avg Temp (°C)']),
            use_container_width=True,
            height=280
        )
        
        # Legend styling
        st.markdown("#### 💡 Map Legend (Average Temperature)")
        st.markdown("""
        <div style="display: flex; gap: 15px; font-size: 0.9rem; align-items: center; margin-top: 5px;">
            <div style="display: flex; align-items: center; gap: 5px;">
                <div style="width: 15px; height: 15px; border-radius: 50%; background-color: #2563eb;"></div>
                <span>&lt; 20°C (Cold)</span>
            </div>
            <div style="display: flex; align-items: center; gap: 5px;">
                <div style="width: 15px; height: 15px; border-radius: 50%; background-color: #16a34a;"></div>
                <span>20-25°C (Mild)</span>
            </div>
            <div style="display: flex; align-items: center; gap: 5px;">
                <div style="width: 15px; height: 15px; border-radius: 50%; background-color: #ca8a04;"></div>
                <span>25-30°C (Warm)</span>
            </div>
            <div style="display: flex; align-items: center; gap: 5px;">
                <div style="width: 15px; height: 15px; border-radius: 50%; background-color: #dc2626;"></div>
                <span>&gt; 30°C (Hot)</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 7-Day Trend Visualizer
    st.markdown("---")
    st.markdown("### 📈 7-Day Regional Temperature Trends")
    
    # Select Region for Line Chart
    selected_region = st.selectbox("Select Region to inspect trend:", list(REGION_COORDS.keys()))
    df_region = df_weather[df_weather['Region'] == selected_region].copy()
    
    df_chart = df_region[['Date', 'MinTemp', 'MaxTemp', 'AvgTemp']].set_index('Date')
    st.line_chart(df_chart, height=280)

else:
    st.warning("No weather forecast data could be loaded. Please click 'Sync Live Data Now' to fetch data.")
