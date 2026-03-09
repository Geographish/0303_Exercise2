#!/usr/bin/env python3
"""
AQI?¿é›£?¶å®¹?•æ??†æ??³æœ¬
çµå??°å???¸¬(AQI)?‡ç¤¾?ƒè????¿é›£?¶å®¹?•æ?)?„è?è¦ºå??†æ?
"""

import os
import pandas as pd
import folium
from folium.plugins import HeatMap
import branca.colormap as cm
from datetime import datetime
import numpy as np
import requests
import math
from dotenv import load_dotenv

# è¼‰å…¥?°å?è®Šæ•¸
load_dotenv()

class ShelterAQIAnalysis:
    def __init__(self):
        # å¾ç’°å¢ƒè??¸è??–è¨­å®?        self.crs_wgs84 = os.getenv('CRS_WGS84', 'EPSG:4326')
        self.crs_twd97 = os.getenv('CRS_TWD97', 'EPSG:3824')
        self.center_lat = float(os.getenv('DEFAULT_CENTER_LAT', '23.8'))
        self.center_lon = float(os.getenv('DEFAULT_CENTER_LON', '120.9'))
        self.default_zoom = int(os.getenv('DEFAULT_ZOOM', '8'))
        
        # ?°å??¨APIè¨­å?
        self.epa_api_key = os.getenv('MOENV_API_KEY')  # ä½¿ç”¨MOENV_API_KEY
        self.epa_base_url = "https://data.moenv.gov.tw/api/v2"  # æ­?¢º?„ç’°å¢ƒéƒ¨APIç¶²å?
        self.aqi_dataset = "AQX_P_432"  # æ­?¢º?„è??™é??ç¨±ï¼ˆå¤§å¯«ï?
        
        # AQIé¡è‰²è¨­å?ï¼ˆç°¡?–ç‚ºä¸‰è‰²ï¼?        self.aqi_colors = {
            'good': '#00E400',        # ç¶ è‰² 0-50
            'moderate': '#FFFF00',     # é»ƒè‰² 51-100
            'unhealthy': '#FF0000'     # ç´…è‰² 101+
        }
        
        # ?¿é›£?€?–æ?è¨­å?
        self.shelter_icons = {
            'indoor': '?¢',  # å®¤å…§
            'outdoor': '??ï¸?  # å®¤å?
        }
        
        # é¢¨éšªç­‰ç?é¡è‰²
        self.risk_colors = {
            'high': '#FF0000',      # ç´…è‰² - High Risk
            'warning': '#FFA500',   # æ©™è‰² - Warning
            'safe': '#00FF00'       # ç¶ è‰² - Safe
        }
    
    def haversine_distance(self, lat1, lon1, lat2, lon2):
        """ä½¿ç”¨Haversine?¬å?è¨ˆç??©é??“ç?è·é›¢ï¼ˆå…¬?Œï?"""
        # å°‡ç?ç·¯åº¦è½‰æ??ºå¼§åº?        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        # Haversine?¬å?
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        # ?°ç??Šå?ï¼ˆå…¬?Œï?
        r = 6371
        return r * c
    
    def simulate_lingkou_aqi(self, aqi_data):
        """?…å?æ¨¡æ“¬ï¼šå??—å£ç«™ç?AQI?¸å€¼æ”¹??50"""
        print("æ­?œ¨?·è??…å?æ¨¡æ“¬ï¼šæ????AQIè¨­ç‚º150...")
        
        for station in aqi_data:
            if '?—å£' in station['station_name']:
                original_aqi = station['aqi']
                station['aqi'] = 150
                print(f"?—å£ç«?AQI å¾?{original_aqi} æ¨¡æ“¬??150")
                break
        
        return aqi_data
    
    def link_shelters_to_aqi_stations(self, shelter_data, aqi_data):
        """ä½¿ç”¨Haversine?¬å?????¿é›£?€?°æ?è¿‘ç?AQIæ¸¬ç?"""
        print("æ­?œ¨????¿é›£?€?°æ?è¿‘ç?AQIæ¸¬ç?...")
        
        shelter_analysis = []
        
        for idx, shelter in shelter_data.iterrows():
            shelter_lat = shelter['ç·¯åº¦']
            shelter_lon = shelter['ç¶“åº¦']
            
            # ?¾åˆ°?€è¿‘ç?AQIæ¸¬ç?
            min_distance = float('inf')
            nearest_station = None
            
            for station in aqi_data:
                station_lat = station['latitude']
                station_lon = station['longitude']
                
                # è¨ˆç?è·é›¢
                distance = self.haversine_distance(shelter_lat, shelter_lon, station_lat, station_lon)
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_station = station
            
            # ?¤æ–·é¢¨éšªç­‰ç?
            aqi_value = nearest_station['aqi'] if nearest_station else None
            is_indoor = shelter.get('is_indoor', False)
            
            if aqi_value is None:
                risk_level = 'unknown'
                risk_reason = '?¡AQIè³‡æ?'
            elif aqi_value > 100 and not is_indoor:
                # é«˜é¢¨?ªï??°è?æ¸¬ç?AQI > 100 ä¸”ç‚º?¶å?ç©ºé?
                risk_level = 'high'
                risk_reason = f'?°è?æ¸¬ç?({nearest_station["station_name"]}) AQI > 100 ä¸”ç‚º?¶å?ç©ºé?'
            elif aqi_value > 50 and not is_indoor:
                # è­¦å?ï¼šé„°è¿‘æ¸¬ç«™AQI > 50 ä¸”ç‚º?¶å?ç©ºé?
                risk_level = 'warning'
                risk_reason = f'?°è?æ¸¬ç?({nearest_station["station_name"]}) AQI > 50 ä¸”ç‚º?¶å?ç©ºé?'
            else:
                # å®‰å…¨ï¼šå®¤?§ç©º?“æ?AQI?¼è?ä½?                risk_level = 'safe'
                risk_reason = 'é¢¨éšªè¼ƒä?ï¼ˆå®¤?§ç©º?“æ?AQI?¼è?ä½ï?'
            
            # å»ºç??†æ?è¨˜é?
            analysis_record = {
                'åºè?': shelter.get('åºè?', ''),
                '?¿é›£?¶å®¹?•æ??ç¨±': shelter.get('?¿é›£?¶å®¹?•æ??ç¨±', ''),
                'ç¸???Šé??®å??€': shelter.get('ç¸???Šé??®å??€', ''),
                '?‘é?': shelter.get('?‘é?', ''),
                '?¿é›£?¶å®¹?•æ??°å?': shelter.get('?¿é›£?¶å®¹?•æ??°å?', ''),
                'ç¶“åº¦': shelter['ç¶“åº¦'],
                'ç·¯åº¦': shelter['ç·¯åº¦'],
                'is_indoor': is_indoor,
                '?è??¶å®¹äººæ•¸': shelter.get('?è??¶å®¹äººæ•¸', ''),
                '?©ç”¨?½å®³é¡åˆ¥': shelter.get('?©ç”¨?½å®³é¡åˆ¥', ''),
                '?€è¿‘AQIæ¸¬ç?': nearest_station['station_name'] if nearest_station else '',
                '?€è¿‘AQIæ¸¬ç?_ç¸??': nearest_station['county'] if nearest_station else '',
                '?€è¿‘AQI?¸å€?: aqi_value,
                'è·é›¢æ¸¬ç?_?¬é?': round(min_distance, 2) if nearest_station else None,
                'é¢¨éšªç­‰ç?': risk_level,
                'é¢¨éšª?Ÿå?': risk_reason
            }
            
            shelter_analysis.append(analysis_record)
        
        print(f"å®Œæ? {len(shelter_analysis)} ?‹é¿????„é¢¨?ªå???)
        return shelter_analysis
    
    def save_shelter_aqi_analysis(self, shelter_analysis, output_file=None):
        """?²å??¿é›£?€AQI?†æ?çµæ??ºCSV"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_aqi_analysis_{timestamp}.csv"
        
        df = pd.DataFrame(shelter_analysis)
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"?¿é›£?€AQI?†æ?çµæ?å·²å„²å­˜è‡³: {output_file}")
        return output_file
    
    def get_aqi_color(self, aqi_value):
        """?¹æ?AQI?¸å€¼å??³å??‰é??²ï?ç°¡å?ä¸‰è‰²ï¼?""
        if aqi_value is None or pd.isna(aqi_value):
            return '#808080'  # ?°è‰² - ?¡è???        
        if aqi_value <= 50:
            return self.aqi_colors['good']
        elif aqi_value <= 100:
            return self.aqi_colors['moderate']
        else:
            return self.aqi_colors['unhealthy']
    
    def get_aqi_level(self, aqi_value):
        """?¹æ?AQI?¸å€¼å??³å??‰ç?ç´?""
        if aqi_value is None or pd.isna(aqi_value):
            return '?¡è???
        
        if aqi_value <= 50:
            return '?¯å¥½'
        elif aqi_value <= 100:
            return '?®é€?
        else:
            return 'ä¸å¥åº?
    
    def fetch_epa_aqi_data(self):
        """å¾ç’°å¢ƒéƒ¨API?²å??³æ?AQIè³‡æ?"""
        if not self.epa_api_key:
            print("è­¦å?ï¼šæœªè¨­å?MOENV_API_KEYï¼Œä½¿?¨æ¨¡?¬è???)
            return self.create_sample_aqi_data()
        
        url = f"{self.epa_base_url}/{self.aqi_dataset}"
        params = {
            'api_key': self.epa_api_key,
            'format': 'json',
            'limit': 1000,
            'sort': 'ImportDate desc'
        }
        
        try:
            print("æ­?œ¨å¾ç’°å¢ƒéƒ¨API?²å?AQIè³‡æ?...")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # ?°å??¨API?æ??´æ¥?¯é™£?—æ ¼å¼ï?ä¸æ˜¯?…å«records?„ç‰©ä»?            if isinstance(data, list):
                records = data
            elif isinstance(data, dict) and 'records' in data:
                records = data['records']
            else:
                print("API?æ??¼å??¯èª¤ï¼Œä½¿?¨æ¨¡?¬è???)
                return self.create_sample_aqi_data()
            
            aqi_data = []
            for record in records:
                try:
                    # è§??åº§æ?ï¼ˆç’°å¢ƒéƒ¨APIä½¿ç”¨TWD97åº§æ?ï¼?                    longitude = float(record.get('longitude', 0))
                    latitude = float(record.get('latitude', 0))
                    
                    # è½‰æ?AQI?¸å€?                    aqi_str = record.get('aqi', '')
                    aqi_value = int(aqi_str) if aqi_str.isdigit() else None
                    
                    aqi_data.append({
                        'station_name': record.get('sitename', '?ªçŸ¥æ¸¬ç?'),
                        'county': record.get('county', '?ªçŸ¥ç¸??'),
                        'latitude': latitude,
                        'longitude': longitude,
                        'aqi': aqi_value,
                        'pm25': record.get('pm2.5', ''),
                        'pm10': record.get('pm10', ''),
                        'o3': record.get('o3', ''),
                        'update_time': record.get('datacreationdate', datetime.now().strftime('%Y-%m-%d %H:%M'))
                    })
                except (ValueError, KeyError) as e:
                    print(f"è§??æ¸¬ç?è³‡æ??‚ç™¼?ŸéŒ¯èª? {e}")
                    continue
            
            print(f"?å??²å? {len(aqi_data)} ç­†AQIæ¸¬ç?è³‡æ?")
            return aqi_data if aqi_data else self.create_sample_aqi_data()
            
        except requests.exceptions.RequestException as e:
            print(f"APIè«‹æ?å¤±æ?: {e}ï¼Œä½¿?¨æ¨¡?¬è???)
            return self.create_sample_aqi_data()
        except Exception as e:
            print(f"è§??AQIè³‡æ??‚ç™¼?ŸéŒ¯èª? {e}ï¼Œä½¿?¨æ¨¡?¬è???)
            return self.create_sample_aqi_data()
    
    def load_shelter_data(self, csv_path):
        """è¼‰å…¥?¿é›£?¶å®¹?•æ?è³‡æ?"""
        try:
            df = pd.read_csv(csv_path, encoding='utf-8')
            print(f"?å?è¼‰å…¥ {len(df)} ç­†é¿??”¶å®¹è??€è³‡æ?")
            
            # æª¢æŸ¥å¿…è?æ¬„ä?
            required_columns = ['ç¶“åº¦', 'ç·¯åº¦']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                print(f"è­¦å?ï¼šç¼ºå°‘å?è¦æ?ä½? {missing_columns}")
                return None
            
            # ?•ç?is_indooræ¬„ä?
            if 'is_indoor' not in df.columns:
                print("è­¦å?ï¼šç¼ºå°‘is_indooræ¬„ä?ï¼Œå?è©¦å?å®¤å…§æ¬„ä??¨æ–·...")
                if 'å®¤å…§' in df.columns:
                    df['is_indoor'] = df['å®¤å…§'].apply(lambda x: True if str(x).strip() == '?? else False)
                else:
                    print("?¡æ?ç¢ºå?å®¤å…§å®¤å??€?‹ï??è¨­?ºå®¤å¤?)
                    df['is_indoor'] = False
            else:
                # å°‡TRUE/FALSEå­—ä¸²è½‰æ??ºå??—å€?                df['is_indoor'] = df['is_indoor'].apply(lambda x: True if str(x).upper() == 'TRUE' else False)
            
            # è³‡æ?æ¸…ç?
            df['ç¶“åº¦'] = pd.to_numeric(df['ç¶“åº¦'], errors='coerce')
            df['ç·¯åº¦'] = pd.to_numeric(df['ç·¯åº¦'], errors='coerce')
            
            # ?æ¿¾?‰æ?åº§æ?è³‡æ?
            valid_df = df.dropna(subset=['ç¶“åº¦', 'ç·¯åº¦'])
            print(f"?‰æ?åº§æ?è³‡æ?: {len(valid_df)} ç­?)
            
            return valid_df
            
        except Exception as e:
            print(f"è¼‰å…¥?¿é›£?¶å®¹?•æ?è³‡æ?å¤±æ?: {e}")
            return None
    
    def create_shelter_popup(self, row):
        """å»ºç??¿é›£?¶å®¹?•æ?å½ˆå‡ºè¦–ç??§å®¹"""
        shelter_type = 'å®¤å…§' if row.get('is_indoor', False) else 'å®¤å?'
        icon = self.shelter_icons['indoor'] if row.get('is_indoor', False) else self.shelter_icons['outdoor']
        
        popup_html = f"""
        <div style="font-family: Arial, sans-serif; width: 280px;">
            <h4 style="margin: 0 0 10px 0; color: #333;">{icon} {row.get('?¿é›£?¶å®¹?•æ??ç¨±', '?ªçŸ¥')}</h4>
            <p style="margin: 5px 0;"><strong>é¡å?:</strong> {shelter_type}</p>
            <p style="margin: 5px 0;"><strong>?°å?:</strong> {row.get('?¿é›£?¶å®¹?•æ??°å?', '?ªçŸ¥')}</p>
            <p style="margin: 5px 0;"><strong>ç¸???‰é®:</strong> {row.get('ç¸???Šé??®å??€', '?ªçŸ¥')}</p>
            <p style="margin: 5px 0;"><strong>?‘é?:</strong> {row.get('?‘é?', '?ªçŸ¥')}</p>
            <p style="margin: 5px 0;"><strong>?è??¶å®¹äººæ•¸:</strong> {row.get('?è??¶å®¹äººæ•¸', '?ªçŸ¥')}</p>
            <p style="margin: 5px 0;"><strong>?©ç”¨?½å®³é¡åˆ¥:</strong> {row.get('?©ç”¨?½å®³é¡åˆ¥', '?ªçŸ¥')}</p>
            <p style="margin: 5px 0;"><strong>?©å??¿é›£å¼±è€…å?ç½?</strong> {'?? if row.get('?©å??¿é›£å¼±è€…å?ç½?, False) else '??}</p>
            <p style="margin: 5px 0;"><strong>ç®¡ç?äº?</strong> {row.get('ç®¡ç?äººå???, '?ªçŸ¥')} ({row.get('ç®¡ç?äººé›»è©?, '?ªçŸ¥')})</p>
            <p style="margin: 5px 0; font-size: 12px; color: #666;"><strong>åº§æ?:</strong> ({row['ç·¯åº¦']:.6f}, {row['ç¶“åº¦']:.6f})</p>
        </div>
        """
        
        return popup_html
    
    def create_aqi_popup(self, station_data):
        """å»ºç?AQIæ¸¬ç?å½ˆå‡ºè¦–ç??§å®¹ï¼ˆç°¡?–æ ¼å¼ï?"""
        aqi = station_data.get('aqi', '?¡è???)
        county = station_data.get('county', '?ªçŸ¥ç¸??')
        color = self.get_aqi_color(aqi if isinstance(aqi, (int, float)) else None)
        level = self.get_aqi_level(aqi if isinstance(aqi, (int, float)) else None)
        
        popup_html = f"""
        <div style="font-family: Arial, sans-serif; width: 220px;">
            <h4 style="margin: 0 0 8px 0; color: #333;">?Œ«ï¸?{station_data.get('station_name', '?ªçŸ¥æ¸¬ç?')}</h4>
            <p style="margin: 4px 0;"><strong>?€?¨åœ°:</strong> {county}</p>
            <p style="margin: 4px 0;"><strong>?³æ?AQI:</strong> <span style="font-size: 20px; font-weight: bold; color: {color};">{aqi}</span></p>
            <p style="margin: 4px 0;"><strong>ç©ºæ°£?è³ª:</strong> <span style="color: {color};">{level}</span></p>
            <p style="margin: 4px 0; font-size: 12px; color: #666;"><strong>?´æ–°?‚é?:</strong> {station_data.get('update_time', '?ªçŸ¥')}</p>
        </div>
        """
        
        return popup_html
    
    def create_sample_aqi_data(self):
        """å»ºç?æ¨¡æ“¬AQIæ¸¬ç?è³‡æ?ï¼ˆç”¨?¼ç¤ºç¯„ï?"""
        # ?°ç£ä¸»è??å?åº§æ?
        cities = [
            {'name': '?°å?', 'lat': 25.0330, 'lon': 121.5654},
            {'name': '?°å?', 'lat': 25.0167, 'lon': 121.4667},
            {'name': 'æ¡ƒå?', 'lat': 24.9936, 'lon': 121.3009},
            {'name': '?°ä¸­', 'lat': 24.1477, 'lon': 120.6736},
            {'name': '?°å?', 'lat': 22.9999, 'lon': 120.2269},
            {'name': 'é«˜é?', 'lat': 22.6273, 'lon': 120.3014},
            {'name': '?ºé?', 'lat': 25.1276, 'lon': 121.7392},
            {'name': '?°ç«¹', 'lat': 24.8138, 'lon': 120.9675},
            {'name': '?‰ç¾©', 'lat': 23.4801, 'lon': 120.4491},
            {'name': 'å®œè˜­', 'lat': 24.6929, 'lon': 121.7705}
        ]
        
        aqi_data = []
        for city in cities:
            # ?Ÿæ??¨æ?AQI?¸å€?            aqi = np.random.randint(20, 180)
            aqi_data.append({
                'station_name': f"{city['name']}æ¸¬ç?",
                'latitude': city['lat'],
                'longitude': city['lon'],
                'aqi': aqi,
                'pm25': np.random.randint(10, 80),
                'pm10': np.random.randint(20, 120),
                'o3': np.random.randint(20, 100),
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M')
            })
        
        return aqi_data
    
    def create_risk_based_map(self, shelter_data, aqi_data, shelter_analysis, output_file=None):
        """å»ºç??ºæ–¼é¢¨éšª?†ç??„åœ°??""
        
        # è¨ˆç??°å?ä¸­å?é»?        all_lats = [row['ç·¯åº¦'] for _, row in shelter_data.iterrows()]
        all_lons = [row['ç¶“åº¦'] for _, row in shelter_data.iterrows()]
        
        if aqi_data:
            all_lats.extend([station['latitude'] for station in aqi_data])
            all_lons.extend([station['longitude'] for station in aqi_data])
        
        center_lat = sum(all_lats) / len(all_lats)
        center_lon = sum(all_lons) / len(all_lons)
        
        # å»ºç??°å?
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # ? å…¥AQI?²é??–ä?ï¼ˆç°¡?–ä??²ï?
        aqi_colormap = cm.LinearColormap(
            colors=[self.aqi_colors['good'], self.aqi_colors['moderate'], self.aqi_colors['unhealthy']],
            vmin=0,
            vmax=150,
            caption='ç©ºæ°£?è³ª?‡æ•¸ (AQI)'
        )
        aqi_colormap.add_to(m)
        
        # ?–å±¤A: AQIæ¸¬ç?
        aqi_layer = folium.FeatureGroup(name='AQIæ¸¬ç?')
        for station in aqi_data:
            aqi = station.get('aqi')
            color = self.get_aqi_color(aqi)
            
            # AQIæ¸¬æ?è¨?            aqi_marker = folium.CircleMarker(
                location=[station['latitude'], station['longitude']],
                radius=12,
                popup=folium.Popup(self.create_aqi_popup(station), max_width=300),
                color='black',
                weight=2,
                fillColor=color,
                fillOpacity=0.8
            )
            aqi_layer.add_child(aqi_marker)
        
        # ?–å±¤B: ?¿é›£?¶å®¹?•æ?ï¼ˆä?é¢¨éšª?†ç?ï¼?        shelter_layer = folium.FeatureGroup(name='?¿é›£?¶å®¹?•æ?ï¼ˆé¢¨?ªå?ç´šï?')
        for analysis_record in shelter_analysis:
            is_indoor = analysis_record['is_indoor']
            risk_level = analysis_record['é¢¨éšªç­‰ç?']
            
            # ?¹æ?é¢¨éšªç­‰ç?æ±ºå?é¡è‰²
            if risk_level == 'high':
                marker_color = self.risk_colors['high']
                marker_size = 10
                symbol = '? ï?'
            elif risk_level == 'warning':
                marker_color = self.risk_colors['warning']
                marker_size = 8
                symbol = '??
            else:
                marker_color = self.risk_colors['safe']
                marker_size = 8
                symbol = '??
            
            # ?¹æ?å®¤å…§å®¤å?æ±ºå?å½¢ç?
            if is_indoor:
                # å®¤å…§?¿é›£?€ - æ­?–¹å½?                shelter_marker = folium.RegularPolygonMarker(
                    location=[analysis_record['ç·¯åº¦'], analysis_record['ç¶“åº¦']],
                    popup=folium.Popup(self.create_risk_popup(analysis_record), max_width=400),
                    number_of_sides=4,  # æ­?–¹å½?                    radius=marker_size,
                    rotation=45,
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"{symbol} {'å®¤å…§' if is_indoor else 'å®¤å?'}?¿é›£?€: {analysis_record['?¿é›£?¶å®¹?•æ??ç¨±']}"
                )
            else:
                # å®¤å??¿é›£?€ - ä¸‰è?å½?                shelter_marker = folium.RegularPolygonMarker(
                    location=[analysis_record['ç·¯åº¦'], analysis_record['ç¶“åº¦']],
                    popup=folium.Popup(self.create_risk_popup(analysis_record), max_width=400),
                    number_of_sides=3,  # ä¸‰è?å½?                    radius=marker_size,
                    rotation=0,
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"{symbol} {'å®¤å…§' if is_indoor else 'å®¤å?'}?¿é›£?€: {analysis_record['?¿é›£?¶å®¹?•æ??ç¨±']}"
                )
            
            shelter_layer.add_child(shelter_marker)
        
        # ? å…¥?–å±¤?°åœ°??        m.add_child(aqi_layer)
        m.add_child(shelter_layer)
        
        # ? å…¥?–å±¤?§åˆ¶
        folium.LayerControl().add_to(m)
        
        # ? å…¥é¢¨éšªçµ±è?è³‡è?
        risk_stats = {
            'high': sum(1 for r in shelter_analysis if r['é¢¨éšªç­‰ç?'] == 'high'),
            'warning': sum(1 for r in shelter_analysis if r['é¢¨éšªç­‰ç?'] == 'warning'),
            'safe': sum(1 for r in shelter_analysis if r['é¢¨éšªç­‰ç?'] == 'safe'),
            'unknown': sum(1 for r in shelter_analysis if r['é¢¨éšªç­‰ç?'] == 'unknown')
        }
        
        stats_html = f"""
        <div style="position: fixed; 
                    top: 80px; right: 10px; width: 300px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:12px; padding: 10px; box-shadow: 3px 3px 3px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0; color: #333;">? ï? é¢¨éšª?†æ?çµ±è?</h4>
        
        <h5 style="margin: 5px 0; color: #FF0000;">?”´ é«˜é¢¨??(AQI > 100 ä¸”æˆ¶å¤?</h5>
        <p style="margin: 2px 0;">?¿é›£?€?¸é?: {risk_stats['high']} ??/p>
        
        <h5 style="margin: 8px 0 5px 0; color: #FFA500;">?? è­¦å? (AQI > 50 ä¸”æˆ¶å¤?</h5>
        <p style="margin: 2px 0;">?¿é›£?€?¸é?: {risk_stats['warning']} ??/p>
        
        <h5 style="margin: 8px 0 5px 0; color: #00FF00;">?Ÿ¢ å®‰å…¨</h5>
        <p style="margin: 2px 0;">?¿é›£?€?¸é?: {risk_stats['safe']} ??/p>
        
        <p style="margin: 8px 0 0 0; font-weight: bold;">ç¸½è?: {len(shelter_analysis)} ??/p>
        
        <h5 style="margin: 10px 0 5px 0; color: #FF6600;">?Œ«ï¸?AQIæ¸¬ç?</h5>
        <p style="margin: 2px 0;">æ¸¬ç??¸é?: {len(aqi_data)} ç«?/p>
        </div>
        """
        
        m.get_root().html.add_child(folium.Element(stats_html))
        
        # ?²å??°å?
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_risk_map_{timestamp}.html"
        
        m.save(output_file)
        print(f"é¢¨éšª?†æ??°å?å·²å„²å­˜è‡³: {output_file}")
        
        return output_file
    
    def create_risk_popup(self, analysis_record):
        """å»ºç?é¢¨éšª?†æ?å½ˆå‡ºè¦–ç??§å®¹"""
        risk_level = analysis_record['é¢¨éšªç­‰ç?']
        risk_color = self.risk_colors.get(risk_level, '#808080')
        
        status_icon = {
            'high': '?”´',
            'warning': '??', 
            'safe': '?Ÿ¢',
            'unknown': '??
        }
        
        popup_html = f"""
        <div style="font-family: Arial, sans-serif; width: 350px;">
            <h4 style="margin: 0 0 8px 0; color: #333;">
                {status_icon.get(risk_level, '??)} {analysis_record['?¿é›£?¶å®¹?•æ??ç¨±']}
            </h4>
            <p style="margin: 4px 0;"><strong>é¢¨éšªç­‰ç?:</strong> 
                <span style="font-size: 16px; font-weight: bold; color: {risk_color};">
                    {risk_level.upper()}
                </span>
            </p>
            <p style="margin: 4px 0;"><strong>é¢¨éšª?Ÿå?:</strong> {analysis_record['é¢¨éšª?Ÿå?']}</p>
            <p style="margin: 4px 0;"><strong>é¡å?:</strong> {'å®¤å…§' if analysis_record['is_indoor'] else 'å®¤å?'}?¿é›£?€</p>
            <p style="margin: 4px 0;"><strong>?°å?:</strong> {analysis_record['?¿é›£?¶å®¹?•æ??°å?']}</p>
            <p style="margin: 4px 0;"><strong>ç¸???‰é®:</strong> {analysis_record['ç¸???Šé??®å??€']} {analysis_record['?‘é?']}</p>
            <p style="margin: 4px 0;"><strong>?€è¿‘AQIæ¸¬ç?:</strong> {analysis_record['?€è¿‘AQIæ¸¬ç?']} ({analysis_record['?€è¿‘AQIæ¸¬ç?_ç¸??']})</p>
            <p style="margin: 4px 0;"><strong>?€è¿‘AQI?¸å€?</strong> 
                <span style="font-weight: bold; color: {self.get_aqi_color(analysis_record['?€è¿‘AQI?¸å€?])};">
                    {analysis_record['?€è¿‘AQI?¸å€?]}
                </span>
            </p>
            <p style="margin: 4px 0;"><strong>è·é›¢æ¸¬ç?:</strong> {analysis_record['è·é›¢æ¸¬ç?_?¬é?']} ?¬é?</p>
            <p style="margin: 4px 0;"><strong>?è??¶å®¹äººæ•¸:</strong> {analysis_record['?è??¶å®¹äººæ•¸']}</p>
            <p style="margin: 4px 0;"><strong>?©ç”¨?½å®³é¡åˆ¥:</strong> {analysis_record['?©ç”¨?½å®³é¡åˆ¥']}</p>
            <p style="margin: 4px 0; font-size: 12px; color: #666;">
                <strong>åº§æ?:</strong> ({analysis_record['ç·¯åº¦']:.6f}, {analysis_record['ç¶“åº¦']:.6f})
            </p>
        </div>
        """
        
        return popup_html
    
    def create_combined_map(self, shelter_data, aqi_data=None, output_file=None):
        """å»ºç?AQIæ¸¬ç??‡é¿??”¶å®¹è??€?„ç??ˆåœ°??""
        
        # å¦‚æ?æ²’æ?AQIè³‡æ?ï¼Œä½¿?¨æ¨¡?¬è???        if aqi_data is None:
            print("?ªæ?ä¾›AQIè³‡æ?ï¼Œä½¿?¨æ¨¡?¬è??™é€²è?ç¤ºç?...")
            aqi_data = self.create_sample_aqi_data()
        
        # è¨ˆç??°å?ä¸­å?é»?        all_lats = [row['ç·¯åº¦'] for _, row in shelter_data.iterrows()]
        all_lons = [row['ç¶“åº¦'] for _, row in shelter_data.iterrows()]
        
        if aqi_data:
            all_lats.extend([station['latitude'] for station in aqi_data])
            all_lons.extend([station['longitude'] for station in aqi_data])
        
        center_lat = sum(all_lats) / len(all_lats)
        center_lon = sum(all_lons) / len(all_lons)
        
        # å»ºç??°å?
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # ? å…¥AQI?²é??–ä?ï¼ˆç°¡?–ä??²ï?
        aqi_colormap = cm.LinearColormap(
            colors=[self.aqi_colors['good'], self.aqi_colors['moderate'], self.aqi_colors['unhealthy']],
            vmin=0,
            vmax=150,
            caption='ç©ºæ°£?è³ª?‡æ•¸ (AQI)'
        )
        aqi_colormap.add_to(m)
        
        # ?–å±¤A: AQIæ¸¬ç?
        aqi_layer = folium.FeatureGroup(name='AQIæ¸¬ç?')
        for station in aqi_data:
            aqi = station.get('aqi')
            color = self.get_aqi_color(aqi)
            
            # AQIæ¸¬æ?è¨?            aqi_marker = folium.CircleMarker(
                location=[station['latitude'], station['longitude']],
                radius=12,
                popup=folium.Popup(self.create_aqi_popup(station), max_width=300),
                color='black',
                weight=2,
                fillColor=color,
                fillOpacity=0.8
            )
            aqi_layer.add_child(aqi_marker)
        
        # ?–å±¤B: ?¿é›£?¶å®¹?•æ?
        shelter_layer = folium.FeatureGroup(name='?¿é›£?¶å®¹?•æ?')
        for idx, row in shelter_data.iterrows():
            is_indoor = row.get('is_indoor', False)
            
            # ?¹æ?å®¤å…§å®¤å?æ±ºå??–æ??Œé???            if is_indoor:
                # å®¤å…§?¿é›£?€ - æ­?–¹å½?                marker_color = '#0066CC'
                marker_size = 8
                # ä½¿ç”¨æ­?–¹å½¢ç¬¦??                square_marker = folium.RegularPolygonMarker(
                    location=[row['ç·¯åº¦'], row['ç¶“åº¦']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=4,  # æ­?–¹å½?                    radius=marker_size,
                    rotation=45,  # ?‹è?45åº¦ä½¿?¶ç?èµ·ä??æ­£?¹å½¢
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"å®¤å…§?¿é›£?€: {row.get('?¿é›£?¶å®¹?•æ??ç¨±', '?ªçŸ¥')}"
                )
                shelter_layer.add_child(square_marker)
            else:
                # å®¤å??¿é›£?€ - ä¸‰è?å½?                marker_color = '#FF6600'
                marker_size = 8
                # ä½¿ç”¨ä¸‰è?å½¢ç¬¦??                triangle_marker = folium.RegularPolygonMarker(
                    location=[row['ç·¯åº¦'], row['ç¶“åº¦']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=3,  # ä¸‰è?å½?                    radius=marker_size,
                    rotation=0,
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"å®¤å??¿é›£?€: {row.get('?¿é›£?¶å®¹?•æ??ç¨±', '?ªçŸ¥')}"
                )
                shelter_layer.add_child(triangle_marker)
        
        # ? å…¥?–å±¤?°åœ°??        m.add_child(aqi_layer)
        m.add_child(shelter_layer)
        
        # ? å…¥?–å±¤?§åˆ¶
        folium.LayerControl().add_to(m)
        
        # ? å…¥çµ±è?è³‡è?
        shelter_stats = {
            'indoor': len(shelter_data[shelter_data['is_indoor'] == True]),
            'outdoor': len(shelter_data[shelter_data['is_indoor'] == False]),
            'total': len(shelter_data)
        }
        
        aqi_stats = {}
        if aqi_data:
            aqi_levels = [self.get_aqi_level(station['aqi']) for station in aqi_data]
            for level in set(aqi_levels):
                aqi_stats[level] = aqi_levels.count(level)
            aqi_stats['total'] = len(aqi_data)
        
        stats_html = f"""
        <div style="position: fixed; 
                    top: 80px; right: 10px; width: 280px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:12px; padding: 10px; box-shadow: 3px 3px 3px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0; color: #333;">?? çµ±è?è³‡è?</h4>
        
        <h5 style="margin: 5px 0; color: #0066CC;">?Ÿ¦ ?¿é›£?¶å®¹?•æ?</h5>
        <p style="margin: 2px 0;">??å®¤å…§: {shelter_stats['indoor']} ??/p>
        <p style="margin: 2px 0;">??å®¤å?: {shelter_stats['outdoor']} ??/p>
        <p style="margin: 2px 0;">ç¸½è?: {shelter_stats['total']} ??/p>
        
        <h5 style="margin: 8px 0 5px 0; color: #FF6600;">?Œ«ï¸?AQIæ¸¬ç?</h5>
        """
        
        for level, count in aqi_stats.items():
            if level != 'total':
                color = self.get_aqi_color(50 if level == " ¨}¦n\ else 100 if level == \´¶³q\ else 150)
                stats_html += f'<p style="margin: 2px 0;"><span style="color: {color};">??/span> {level}: {count} ç«?/p>'
        
        if 'total' in aqi_stats:
            stats_html += f'<p style="margin: 2px 0; font-weight: bold;">ç¸½è?: {aqi_stats["total"]} ç«?/p>'
        
        stats_html += '</div>'
        
        m.get_root().html.add_child(folium.Element(stats_html))
        
        # ?²å??°å?
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_aqi_map_{timestamp}.html"
        
        m.save(output_file)
        print(f"?°å?å·²å„²å­˜è‡³: {output_file}")
        
        return output_file
        
        if aqi_data:
            all_lats.extend([station['latitude'] for station in aqi_data])
            all_lons.extend([station['longitude'] for station in aqi_data])
        
        center_lat = sum(all_lats) / len(all_lats)
        center_lon = sum(all_lons) / len(all_lons)
        
        # å»ºç??°å?
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # ? å…¥AQI?²é??–ä?ï¼ˆç°¡?–ä??²ï?
        aqi_colormap = cm.LinearColormap(
            colors=[self.aqi_colors['good'], self.aqi_colors['moderate'], self.aqi_colors['unhealthy']],
            vmin=0,
            vmax=150,
            caption='ç©ºæ°£?è³ª?‡æ•¸ (AQI)'
        )
        aqi_colormap.add_to(m)
        
        # ?–å±¤A: AQIæ¸¬ç?
        aqi_layer = folium.FeatureGroup(name='AQIæ¸¬ç?')
        for station in aqi_data:
            aqi = station.get('aqi')
            color = self.get_aqi_color(aqi)
            
            # AQIæ¸¬æ?è¨?            aqi_marker = folium.CircleMarker(
                location=[station['latitude'], station['longitude']],
                radius=12,
                popup=folium.Popup(self.create_aqi_popup(station), max_width=300),
                color='black',
                weight=2,
                fillColor=color,
                fillOpacity=0.8
            )
            aqi_layer.add_child(aqi_marker)
        
        # ?–å±¤B: ?¿é›£?¶å®¹?•æ?
        shelter_layer = folium.FeatureGroup(name='?¿é›£?¶å®¹?•æ?')
        for idx, row in shelter_data.iterrows():
            is_indoor = row.get('is_indoor', False)
            
            # ?¹æ?å®¤å…§å®¤å?æ±ºå??–æ??Œé???            if is_indoor:
                # å®¤å…§?¿é›£?€ - æ­?–¹å½?                marker_color = '#0066CC'
                marker_size = 8
                # ä½¿ç”¨æ­?–¹å½¢ç¬¦??                square_marker = folium.RegularPolygonMarker(
                    location=[row['ç·¯åº¦'], row['ç¶“åº¦']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=4,  # æ­?–¹å½?                    radius=marker_size,
                    rotation=45,  # ?‹è?45åº¦ä½¿?¶ç?èµ·ä??æ­£?¹å½¢
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"å®¤å…§?¿é›£?€: {row.get('?¿é›£?¶å®¹?•æ??ç¨±', '?ªçŸ¥')}"
                )
                shelter_layer.add_child(square_marker)
            else:
                # å®¤å??¿é›£?€ - ä¸‰è?å½?                marker_color = '#FF6600'
                marker_size = 8
                # ä½¿ç”¨ä¸‰è?å½¢ç¬¦??                triangle_marker = folium.RegularPolygonMarker(
                    location=[row['ç·¯åº¦'], row['ç¶“åº¦']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=3,  # ä¸‰è?å½?                    radius=marker_size,
                    rotation=0,
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"å®¤å??¿é›£?€: {row.get('?¿é›£?¶å®¹?•æ??ç¨±', '?ªçŸ¥')}"
                )
                shelter_layer.add_child(triangle_marker)
        
        # ? å…¥?–å±¤?°åœ°??        m.add_child(aqi_layer)
        m.add_child(shelter_layer)
        
        # ? å…¥?–å±¤?§åˆ¶
        folium.LayerControl().add_to(m)
        
        # ? å…¥çµ±è?è³‡è?
        shelter_stats = {
            'indoor': len(shelter_data[shelter_data['is_indoor'] == True]),
            'outdoor': len(shelter_data[shelter_data['is_indoor'] == False]),
            'total': len(shelter_data)
        }
        
        aqi_stats = {}
        if aqi_data:
            aqi_levels = [self.get_aqi_level(station['aqi']) for station in aqi_data]
            for level in set(aqi_levels):
                aqi_stats[level] = aqi_levels.count(level)
            aqi_stats['total'] = len(aqi_data)
        
        stats_html = f"""
        <div style="position: fixed; 
                    top: 80px; right: 10px; width: 280px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:12px; padding: 10px; box-shadow: 3px 3px 3px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0; color: #333;">?? çµ±è?è³‡è?</h4>
        
        <h5 style="margin: 5px 0; color: #0066CC;">?Ÿ¦ ?¿é›£?¶å®¹?•æ?</h5>
        <p style="margin: 2px 0;">??å®¤å…§: {shelter_stats['indoor']} ??/p>
        <p style="margin: 2px 0;">??å®¤å?: {shelter_stats['outdoor']} ??/p>
        <p style="margin: 2px 0;">ç¸½è?: {shelter_stats['total']} ??/p>
        
        <h5 style="margin: 8px 0 5px 0; color: #FF6600;">?Œ«ï¸?AQIæ¸¬ç?</h5>
        """
        
        for level, count in aqi_stats.items():
            if level != 'total':
                color = self.get_aqi_color(50 if level == " ¨}¦n\ else 100 if level == \´¶³q\ else 150)
                stats_html += f'<p style="margin: 2px 0;"><span style="color: {color};">??/span> {level}: {count} ç«?/p>'
        
        if 'total' in aqi_stats:
            stats_html += f'<p style="margin: 2px 0; font-weight: bold;">ç¸½è?: {aqi_stats["total"]} ç«?/p>'
        
        stats_html += '</div>'
        
        m.get_root().html.add_child(folium.Element(stats_html))
        
        # ?²å??°å?
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_aqi_map_{timestamp}.html"
        
        m.save(output_file)
        print(f"çµå??°å?å·²å„²å­˜è‡³: {output_file}")
        
        return output_file
    
    def generate_analysis_report(self, shelter_data, aqi_data=None, output_file=None):
        """?Ÿæ??†æ??±å?"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/analysis_report_{timestamp}.md"
        
        report_content = f"""# AQI?¿é›£?¶å®¹?•æ??†æ??±å?

## ?†æ??‚é?
{datetime.now().strftime('%Yå¹?m??d??%H:%M:%S')}

## åº§æ?ç³»çµ±
- WGS84: {self.crs_wgs84}
- TWD97: {self.crs_twd97}

## ?¿é›£?¶å®¹?•æ?çµ±è?
"""
        
        # ?¿é›£?€çµ±è?
        shelter_stats = {
            'indoor': len(shelter_data[shelter_data['is_indoor'] == True]),
            'outdoor': len(shelter_data[shelter_data['is_indoor'] == False]),
            'total': len(shelter_data)
        }
        
        report_content += f"""
- ç¸½è?: {shelter_stats['total']} ??- å®¤å…§?¿é›£?€: {shelter_stats['indoor']} ??({shelter_stats['indoor']/shelter_stats['total']*100:.1f}%)
- å®¤å??¿é›£?€: {shelter_stats['outdoor']} ??({shelter_stats['outdoor']/shelter_stats['total']*100:.1f}%)

## ç¸???†ä?
"""
        
        # ç¸??çµ±è?
        county_stats = shelter_data['ç¸???Šé??®å??€'].str.split().str[0].value_counts()
        for county, count in county_stats.head(10).items():
            report_content += f"- {county}: {count} ?•\n"
        
        if aqi_data:
            report_content += f"""
## AQIæ¸¬ç?çµ±è?
- ç¸½è?: {len(aqi_data)} ç«?
### ç©ºæ°£?è³ª?†ä?
"""
            aqi_levels = [self.get_aqi_level(station['aqi']) for station in aqi_data]
            level_counts = {}
            for level in set(aqi_levels):
                level_counts[level] = aqi_levels.count(level)
            
            for level, count in sorted(level_counts.items(), key=lambda x: x[1], reverse=True):
                report_content += f"- {level}: {count} ç«™\n"
        
        report_content += f"""
## ?†æ?çµè?
1. ?¬å??ç??ˆä??°å???¸¬(AQI)?‡ç¤¾?ƒè????¿é›£?¶å®¹?•æ?)
2. å®¤å…§?¿é›£?€ä½”æ? {shelter_stats['indoor']/shelter_stats['total']*100:.1f}%ï¼Œåœ¨ç©ºæ°£?è³ªä¸ä½³?‚æ?ä¾›è?ä½³ä?è­?3. å»ºè­°?¨ç©ºæ°??è³ªæƒ¡?–æ?ï¼Œå„ª?ˆè€ƒæ…®å®¤å…§?¿é›£?€
4. è¦–è¦º?–åœ°?–å·²?Ÿæ?ï¼Œå¯?¥ç?ç©ºé??†ä??œä?

---
*?±å???AQI?¿é›£?¶å®¹?•æ??†æ?ç³»çµ± ?ªå??Ÿæ?*
"""
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"?†æ??±å?å·²å„²å­˜è‡³: {output_file}")
        return output_file

def main():
    """ä¸»ç?å¼?""
    print("?‹å??·è?AQI?¿é›£?¶å®¹?•æ??…å?æ¨¡æ“¬?‡é¢¨?ªå???..")
    
    try:
        # ?å??–å??å™¨
        analyzer = ShelterAQIAnalysis()
        
        # è¼‰å…¥?¿é›£?¶å®¹?•æ?è³‡æ?
        print("\næ­?œ¨è¼‰å…¥?¿é›£?¶å®¹?•æ?è³‡æ?...")
        shelter_data = analyzer.load_shelter_data('data/shelters_cleaned.csv')
        
        if shelter_data is None:
            print("è¼‰å…¥?¿é›£?¶å®¹?•æ?è³‡æ?å¤±æ?")
            return
        
        # ?²å??Ÿå¯¦AQIè³‡æ?
        print("\næ­?œ¨?²å??°å??¨AQIè³‡æ?...")
        aqi_data = analyzer.fetch_epa_aqi_data()
        
        # ?…å?æ¨¡æ“¬ï¼šå??—å£ç«™AQIè¨­ç‚º150
        aqi_data = analyzer.simulate_lingkou_aqi(aqi_data)
        
        # ????¿é›£?€?°æ?è¿‘AQIæ¸¬ç?ä¸¦é€²è?é¢¨éšª?†æ?
        print("\næ­?œ¨?²è?é¢¨éšª?†æ?...")
        shelter_analysis = analyzer.link_shelters_to_aqi_stations(shelter_data, aqi_data)
        
        # ?²å??†æ?çµæ?
        print("\næ­?œ¨?²å??†æ?çµæ?...")
        analysis_file = analyzer.save_shelter_aqi_analysis(shelter_analysis)
        
        # å»ºç??ä??ˆåœ°?–ï?æ­?–¹å½?ä¸‰è?å½??“å½¢ï¼?        print("\næ­?œ¨å»ºç??°å?...")
        map_file = analyzer.create_combined_map(shelter_data, aqi_data)
        
        # ?Ÿæ??†æ??±å?
        print("\næ­?œ¨?Ÿæ??†æ??±å?...")
        report_file = analyzer.generate_analysis_report(shelter_data, aqi_data)
        
        print(f"\n=== ?…å?æ¨¡æ“¬?‡é¢¨?ªå??å???===")
        print(f"?°å?: {map_file}")
        print(f"?†æ?çµæ?CSV: {analysis_file}")
        print(f"?†æ??±å?: {report_file}")
        print("\n?¯ä»¥?¨ç€è¦½?¨ä¸­?‹å?HTMLæª”æ??¥ç??°å?")
        print("?ç¤ºï¼šå³ä¸Šè??¯é??œAQIæ¸¬ç??Œé¿??”¶å®¹è??€?–å±¤")
        
    except Exception as e:
        print(f"ç¨‹å??·è??¼ç??¯èª¤: {e}")

if __name__ == "__main__":
    main()
