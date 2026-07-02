import os
import json
import pandas as pd
import requests
import urllib3
from datetime import datetime
import sqlite3
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

DB_NAME = "weather_data.db"

# Disable SSL verification warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# API Configuration
API_KEY = os.getenv("CWA_API_KEY", "CWA-6468B863-7707-4966-A830-38D117BAF20D")
CWA_FA0010_001_URL = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-A0010-001?Authorization={API_KEY}&format=JSON"
CWA_FD0047_091_URL = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-D0047-091?Authorization={API_KEY}&format=JSON"

# Open-Meteo API URL for Taiwan's 6 agricultural regions
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast?latitude=24.85,23.95,22.80,24.60,23.80,22.75&longitude=121.25,120.80,120.45,121.60,121.40,121.00&daily=temperature_2m_max,temperature_2m_min&timezone=Asia/Taipei"

# Local Fallback File
LOCAL_FD_JSON = "F-D0047-091.json"

# Agricultural Region Mapping
REGION_MAPPING = {
    '基隆市': '北部地區',
    '臺北市': '北部地區',
    '新北市': '北部地區',
    '桃園市': '北部地區',
    '新竹市': '北部地區',
    '新竹縣': '北部地區',
    '苗栗縣': '北部地區',
    '臺中市': '中部地區',
    '彰化縣': '中部地區',
    '南投縣': '中部地區',
    '雲林縣': '中部地區',
    '嘉義市': '中部地區',
    '嘉義縣': '中部地區',
    '臺南市': '南部地區',
    '高雄市': '南部地區',
    '屏東縣': '南部地區',
    '宜蘭縣': '東北部地區',
    '花蓮縣': '東部地區',
    '臺東縣': '東南部地區'
}

def extract_val(time_item, key_type):
    """
    Extracts numerical value from weather element time structures flexibly.
    """
    val_obj = time_item.get('ElementValue')
    if val_obj:
        if isinstance(val_obj, dict):
            if key_type == 'max':
                return val_obj.get('MaxTemperature') or val_obj.get('Temperature')
            else:
                return val_obj.get('MinTemperature') or val_obj.get('Temperature')
        elif isinstance(val_obj, list) and len(val_obj) > 0:
            return val_obj[0].get('value') or val_obj[0].get('Temperature')
            
    val_obj = time_item.get('elementValue')
    if val_obj:
        if isinstance(val_obj, dict):
            if key_type == 'max':
                return val_obj.get('MaxTemperature') or val_obj.get('Temperature') or val_obj.get('value')
            else:
                return val_obj.get('MinTemperature') or val_obj.get('Temperature') or val_obj.get('value')
        elif isinstance(val_obj, list) and len(val_obj) > 0:
            return val_obj[0].get('value')
            
    param_obj = time_item.get('parameter')
    if param_obj:
        if isinstance(param_obj, dict):
            return param_obj.get('parameterName')
        elif isinstance(param_obj, list) and len(param_obj) > 0:
            return param_obj[0].get('parameterName')
            
    return time_item.get('parameterName')

def parse_f_a0010_001(json_data):
    """
    Parses F-A0010-001 (Agricultural Forecast) format.
    """
    records = json_data.get("records", {})
    locations = records.get("location", []) or records.get("Location", [])
    
    if not locations:
        raise ValueError("No locations found in F-A0010-001 records.")
        
    print(f"Parsing F-A0010-001 format with {len(locations)} locations.")
    regional_data = {}
    
    for loc in locations:
        region_name = loc.get("locationName") or loc.get("LocationName")
        if not region_name:
            continue
            
        # Clean region name to match standard 6 agricultural regions
        mapped_region = None
        for target in ['北部地區', '中部地區', '南部地區', '東北部地區', '東南部地區', '東部地區']:
            if target in region_name or region_name in target:
                mapped_region = target
                break
                
        if not mapped_region:
            continue
            
        regional_data.setdefault(mapped_region, {})
        we_list = loc.get("weatherElement", []) or loc.get("WeatherElement", [])
        
        max_t_element = None
        min_t_element = None
        for we in we_list:
            name = we.get("elementName") or we.get("ElementName")
            if name in ["最高溫度", "MaxT", "MaxTemperature"]:
                max_t_element = we
            elif name in ["最低溫度", "MinT", "MinTemperature"]:
                min_t_element = we
                
        if max_t_element:
            for t in max_t_element.get("time", []) or max_t_element.get("Time", []):
                st = t.get("startTime") or t.get("StartTime") or t.get("dataTime") or t.get("DataTime")
                if not st:
                    continue
                date_str = st.split("T")[0]
                val = extract_val(t, 'max')
                if val is not None:
                    regional_data[mapped_region].setdefault(date_str, {'min': [], 'max': []})
                    regional_data[mapped_region][date_str]['max'].append(float(val))
                    
        if min_t_element:
            for t in min_t_element.get("time", []) or min_t_element.get("Time", []):
                st = t.get("startTime") or t.get("StartTime") or t.get("dataTime") or t.get("DataTime")
                if not st:
                    continue
                date_str = st.split("T")[0]
                val = extract_val(t, 'min')
                if val is not None:
                    regional_data[mapped_region].setdefault(date_str, {'min': [], 'max': []})
                    regional_data[mapped_region][date_str]['min'].append(float(val))
                    
    # Format to DataFrame
    rows = []
    for region, dates in regional_data.items():
        for date, temps in dates.items():
            if not temps['min'] or not temps['max']:
                continue
            r_min = min(temps['min'])
            r_max = max(temps['max'])
            r_avg = (r_min + r_max) / 2
            rows.append({
                'Date': date,
                'Region': region,
                'MinTemp': round(r_min, 1),
                'MaxTemp': round(r_max, 1),
                'AvgTemp': round(r_avg, 1)
            })
            
    df = pd.DataFrame(rows)
    return df

def parse_f_d0047_091(json_data):
    """
    Parses F-D0047-091 (County Weekly Forecast) format and aggregates to agricultural regions.
    """
    dataset = json_data.get("cwaopendata", {}).get("Dataset", {})
    if not dataset:
        dataset = json_data.get("records", {})
        
    locations = dataset.get("Locations", {}) or dataset
    location_list = locations.get("Location", []) or dataset.get("location", [])
    
    if not location_list:
        raise ValueError("No location records found in F-D0047-091 JSON.")
        
    print(f"Parsing and aggregating F-D0047-091 format with {len(location_list)} locations.")
    
    # county_data[county][date] = { 'min': [...], 'max': [...] }
    county_data = {}
    
    for loc in location_list:
        county_name = loc.get("LocationName") or loc.get("locationName")
        if not county_name or county_name not in REGION_MAPPING:
            continue
            
        county_data.setdefault(county_name, {})
        we_list = loc.get("WeatherElement", []) or loc.get("weatherElement", [])
        
        max_t_element = None
        min_t_element = None
        for we in we_list:
            name = we.get("ElementName") or we.get("elementName")
            if name in ["最高溫度", "MaxT", "MaxTemperature"]:
                max_t_element = we
            elif name in ["最低溫度", "MinT", "MinTemperature"]:
                min_t_element = we
                
        if max_t_element:
            for t in max_t_element.get("Time", []) or max_t_element.get("time", []):
                st = t.get("StartTime") or t.get("dataTime") or t.get("startTime") or t.get("DataTime")
                if not st:
                    continue
                date_str = st.split("T")[0]
                val = extract_val(t, 'max')
                if val is not None:
                    county_data[county_name].setdefault(date_str, {'min': [], 'max': []})
                    county_data[county_name][date_str]['max'].append(float(val))
                    
        if min_t_element:
            for t in min_t_element.get("Time", []) or min_t_element.get("time", []):
                st = t.get("StartTime") or t.get("dataTime") or t.get("startTime") or t.get("DataTime")
                if not st:
                    continue
                date_str = st.split("T")[0]
                val = extract_val(t, 'min')
                if val is not None:
                    county_data[county_name].setdefault(date_str, {'min': [], 'max': []})
                    county_data[county_name][date_str]['min'].append(float(val))
                    
    # Aggregate counties by region and date
    regional_raw = {}
    for county, dates in county_data.items():
        region = REGION_MAPPING[county]
        regional_raw.setdefault(region, {})
        for date, temps in dates.items():
            if not temps['min'] or not temps['max']:
                continue
            # For each county, daily min is min of the list, daily max is max of the list
            c_min = min(temps['min'])
            c_max = max(temps['max'])
            
            regional_raw[region].setdefault(date, {'min_list': [], 'max_list': []})
            regional_raw[region][date]['min_list'].append(c_min)
            regional_raw[region][date]['max_list'].append(c_max)
            
    rows = []
    for region, dates in regional_raw.items():
        for date, lists in dates.items():
            if not lists['min_list'] or not lists['max_list']:
                continue
            avg_min = sum(lists['min_list']) / len(lists['min_list'])
            avg_max = sum(lists['max_list']) / len(lists['max_list'])
            avg_temp = (avg_min + avg_max) / 2
            rows.append({
                'Date': date,
                'Region': region,
                'MinTemp': round(avg_min, 1),
                'MaxTemp': round(avg_max, 1),
                'AvgTemp': round(avg_temp, 1)
            })
            
    df = pd.DataFrame(rows)
    return df

def init_db():
    """
    Initializes the SQLite3 database and creates the forecast table if it doesn't exist.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_forecasts (
            date TEXT,
            region TEXT,
            min_temp REAL,
            max_temp REAL,
            avg_temp REAL,
            fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (date, region)
        );
    """)
    conn.commit()
    conn.close()

def save_to_db(df):
    """
    Saves/replaces DataFrame contents into the SQLite3 database.
    """
    init_db()
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    rows_inserted = 0
    for idx, row in df.iterrows():
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO weather_forecasts (date, region, min_temp, max_temp, avg_temp)
                VALUES (?, ?, ?, ?, ?)
            """, (str(row['Date']), str(row['Region']), float(row['MinTemp']), float(row['MaxTemp']), float(row['AvgTemp'])))
            rows_inserted += 1
        except Exception as e:
            print(f"Error inserting row into SQLite database: {e}")
            
    conn.commit()
    conn.close()
    print(f"Saved aggregated forecast to SQLite database {DB_NAME}. Rows updated: {rows_inserted}")

def fetch_and_parse_open_meteo():
    """
    Fetches live weather forecast data from the free Open-Meteo API
    for the 6 agricultural regions of Taiwan.
    """
    print("Attempting to fetch forecast from Open-Meteo API...")
    regions = ['北部地區', '中部地區', '南部地區', '東北部地區', '東部地區', '東南部地區']
    
    response = requests.get(OPEN_METEO_URL, verify=False, timeout=15)
    if response.status_code != 200:
        raise ValueError(f"Open-Meteo API returned status code {response.status_code}")
        
    json_data = response.json()
    if not isinstance(json_data, list) or len(json_data) != 6:
        raise ValueError("Invalid Open-Meteo multi-location JSON response structure.")
        
    rows = []
    for idx, item in enumerate(json_data):
        region = regions[idx]
        daily = item.get("daily", {})
        times = daily.get("time", [])
        max_temps = daily.get("temperature_2m_max", [])
        min_temps = daily.get("temperature_2m_min", [])
        
        for t, min_t, max_t in zip(times, min_temps, max_temps):
            if min_t is None or max_t is None:
                continue
            avg_t = (min_t + max_t) / 2
            rows.append({
                'Date': str(t),
                'Region': region,
                'MinTemp': round(float(min_t), 1),
                'MaxTemp': round(float(max_t), 1),
                'AvgTemp': round(float(avg_t), 1)
            })
            
    df = pd.DataFrame(rows)
    return df

def fetch_and_save_data():
    """
    Main function to orchestrate fetching and saving to CSV and SQLite3 DB.
    """
    df = None
    
    # Step 1: Try Open-Meteo API (Primary)
    try:
        df = fetch_and_parse_open_meteo()
        print("Successfully fetched and parsed data from Open-Meteo API.")
    except Exception as e:
        print(f"Error fetching from Open-Meteo API: {e}")
        
    # Step 2: Try CWA F-A0010-001 API (Fallback 1)
    if df is None:
        print("Attempting fallback to fetch F-A0010-001 agricultural forecast from CWA API...")
        try:
            response = requests.get(CWA_FA0010_001_URL, verify=False, timeout=15)
            if response.status_code == 200:
                json_data = response.json()
                df = parse_f_a0010_001(json_data)
                print("Successfully fetched and parsed data from F-A0010-001 API.")
            else:
                print(f"F-A0010-001 API returned status code {response.status_code}.")
        except Exception as e:
            print(f"Error fetching from F-A0010-001 API: {e}")
            
    # Step 3: Try CWA F-D0047-091 API (Fallback 2)
    if df is None:
        print("Falling back to fetch F-D0047-091 from CWA API...")
        try:
            response = requests.get(CWA_FD0047_091_URL, verify=False, timeout=15)
            if response.status_code == 200:
                json_data = response.json()
                # Save CWA data to LOCAL_FD_JSON for future offline fallback
                with open(LOCAL_FD_JSON, 'w', encoding='utf-8') as f:
                    json.dump(json_data, f, ensure_ascii=False, indent=4)
                df = parse_f_d0047_091(json_data)
                print("Successfully fetched and parsed fallback data from F-D0047-091 API.")
            else:
                print(f"F-D0047-091 API returned status code {response.status_code}.")
        except Exception as e:
            print(f"Error fetching from F-D0047-091 API: {e}")
            
    # Step 4: Fallback to local F-D0047-091.json file (Offline Fallback)
    if df is None:
        print("Falling back to local F-D0047-091.json file...")
        try:
            if os.path.exists(LOCAL_FD_JSON):
                with open(LOCAL_FD_JSON, 'r', encoding='utf-8') as f:
                    json_data = json.load(f)
                df = parse_f_d0047_091(json_data)
                print("Successfully parsed fallback data from local F-D0047-091.json.")
            else:
                print(f"Local fallback file {LOCAL_FD_JSON} not found.")
        except Exception as e:
            print(f"Error loading local fallback file: {e}")
            
    # Step 5: Write to CSV and SQLite3 Database
    if df is not None and not df.empty:
        df = df.sort_values(by=['Date', 'Region']).reset_index(drop=True)
        
        # Save to CSV
        csv_filename = "weather_data.csv"
        df.to_csv(csv_filename, index=False, encoding='utf-8')
        print(f"Saved aggregated forecast to {csv_filename}. Total records: {len(df)}")
        
        # Save to SQLite3
        save_to_db(df)
        
        return True
    else:
        print("Failed to gather weather data. No CSV or DB written.")
        return False

if __name__ == "__main__":
    fetch_and_save_data()
