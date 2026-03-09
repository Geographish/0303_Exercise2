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

# 載入環境變數
load_dotenv()

class ShelterAQIAnalysis:
    def __init__(self):
        # 從環境變數讀取設定
        self.crs_wgs84 = os.getenv('CRS_WGS84', 'EPSG:4326')
        self.crs_twd97 = os.getenv('CRS_TWD97', 'EPSG:3824')
        self.center_lat = float(os.getenv('DEFAULT_CENTER_LAT', '23.8'))
        self.center_lon = float(os.getenv('DEFAULT_CENTER_LON', '120.9'))
        self.default_zoom = int(os.getenv('DEFAULT_ZOOM', '8'))
        
        # 環境部API設定
        self.epa_api_key = os.getenv('MOENV_API_KEY')  # 使用MOENV_API_KEY
        self.epa_base_url = "https://data.moenv.gov.tw/api/v2"  # 正確的環境部API網址
        self.aqi_dataset = "AQX_P_432"  # 正確的資料集名稱（大寫）
        
        # AQI顏色設定（簡化為三色）
        self.aqi_colors = {
            'good': '#00E400',        # 綠色 0-50
            'moderate': '#FFFF00',     # 黃色 51-100
            'unhealthy': '#FF0000'     # 紅色 101+
        }
        
        # 風險等級顏色
        self.risk_colors = {
            'high': '#FF0000',      # 紅色 - High Risk
            'warning': '#FFA500',   # 橙色 - Warning
            'safe': '#00FF00'       # 綠色 - Safe
        }
    
    def haversine_distance(self, lat1, lon1, lat2, lon2):
        """使用Haversine公式計算兩點間的距離（公里）"""
        # 將經緯度轉換為弧度
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        # Haversine公式
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        # 地球半徑（公里）
        r = 6371
        return r * c
    
    def simulate_lingkou_aqi(self, aqi_data):
        """情境模擬：將林口站的AQI數值改為150"""
        print("正在執行情境模擬：林口站AQI設為150...")
        
        for station in aqi_data:
            if '林口' in station['station_name']:
                original_aqi = station['aqi']
                station['aqi'] = 150
                print(f"林口站 AQI 從 {original_aqi} 模擬為 150")
                break
        
        return aqi_data
    
    def link_shelters_to_aqi_stations(self, shelter_data, aqi_data):
        """使用Haversine公式連結避難所到最近的AQI測站"""
        print("正在連結避難所到最近的AQI測站...")
        
        shelter_analysis = []
        
        for idx, shelter in shelter_data.iterrows():
            shelter_lat = shelter['緯度']
            shelter_lon = shelter['經度']
            
            # 找到最近的AQI測站
            min_distance = float('inf')
            nearest_station = None
            
            for station in aqi_data:
                station_lat = station['latitude']
                station_lon = station['longitude']
                
                # 計算距離
                distance = self.haversine_distance(shelter_lat, shelter_lon, station_lat, station_lon)
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_station = station
            
            # 判斷風險等級
            aqi_value = nearest_station['aqi'] if nearest_station else None
            is_indoor = shelter.get('is_indoor', False)
            
            if aqi_value is None:
                risk_level = 'unknown'
                risk_reason = '無AQI資料'
            elif aqi_value > 100 and not is_indoor:
                # 高風險：鄰近測站AQI > 100 且為戶外空間
                risk_level = 'high'
                risk_reason = f'鄰近測站({nearest_station["station_name"]}) AQI > 100 且為戶外空間'
            elif aqi_value > 50 and not is_indoor:
                # 警告：鄰近測站AQI > 50 且為戶外空間
                risk_level = 'warning'
                risk_reason = f'鄰近測站({nearest_station["station_name"]}) AQI > 50 且為戶外空間'
            else:
                # 安全：室內空間或AQI值較低
                risk_level = 'safe'
                risk_reason = '風險較低（室內空間或AQI值較低）'
            
            # 建立分析記錄
            analysis_record = {
                '序號': shelter.get('序號', ''),
                '避難收容處所名稱': shelter.get('避難收容處所名稱', ''),
                '縣市及鄉鎮市區': shelter.get('縣市及鄉鎮市區', ''),
                '村里': shelter.get('村里', ''),
                '避難收容處所地址': shelter.get('避難收容處所地址', ''),
                '經度': shelter['經度'],
                '緯度': shelter['緯度'],
                'is_indoor': is_indoor,
                '預計收容人數': shelter.get('預計收容人數', ''),
                '適用災害類別': shelter.get('適用災害類別', ''),
                '最近AQI測站': nearest_station['station_name'] if nearest_station else '',
                '最近AQI測站_縣市': nearest_station['county'] if nearest_station else '',
                '最近AQI數值': aqi_value,
                '距離測站_公里': round(min_distance, 2) if nearest_station else None,
                '風險等級': risk_level,
                '風險原因': risk_reason
            }
            
            shelter_analysis.append(analysis_record)
        
        print(f"完成 {len(shelter_analysis)} 個避難所的風險分析")
        return shelter_analysis
    
    def save_shelter_aqi_analysis(self, shelter_analysis, output_file=None):
        """儲存避難所AQI分析結果為CSV"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_aqi_analysis_{timestamp}.csv"
        
        df = pd.DataFrame(shelter_analysis)
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"避難所AQI分析結果已儲存至: {output_file}")
        return output_file
    
    def get_aqi_color(self, aqi_value):
        """根據AQI數值回傳對應顏色（簡化三色）"""
        if aqi_value is None or pd.isna(aqi_value):
            return '#808080'  # 灰色 - 無資料
        
        if aqi_value <= 50:
            return self.aqi_colors['good']
        elif aqi_value <= 100:
            return self.aqi_colors['moderate']
        else:
            return self.aqi_colors['unhealthy']
    
    def get_aqi_level(self, aqi_value):
        """根據AQI數值回傳對應等級"""
        if aqi_value is None or pd.isna(aqi_value):
            return '無資料'
        
        if aqi_value <= 50:
            return '良好'
        elif aqi_value <= 100:
            return '普通'
        else:
            return '不健康'
    
    def fetch_epa_aqi_data(self):
        """從環境部API獲取即時AQI資料"""
        if not self.epa_api_key:
            print("警告：未設定MOENV_API_KEY，使用模擬資料")
            return self.create_sample_aqi_data()
        
        url = f"{self.epa_base_url}/{self.aqi_dataset}"
        params = {
            'api_key': self.epa_api_key,
            'format': 'json',
            'limit': 1000,
            'sort': 'ImportDate desc'
        }
        
        try:
            print("正在從環境部API獲取AQI資料...")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # 環境部API回應直接是陣列格式，不是包含records的物件
            if isinstance(data, list):
                records = data
            elif isinstance(data, dict) and 'records' in data:
                records = data['records']
            else:
                print("API回應格式錯誤，使用模擬資料")
                return self.create_sample_aqi_data()
            
            aqi_data = []
            for record in records:
                try:
                    # 解析座標（環境部API使用TWD97座標）
                    longitude = float(record.get('longitude', 0))
                    latitude = float(record.get('latitude', 0))
                    
                    # 轉換AQI數值
                    aqi_str = record.get('aqi', '')
                    aqi_value = int(aqi_str) if aqi_str.isdigit() else None
                    
                    aqi_data.append({
                        'station_name': record.get('sitename', '未知測站'),
                        'county': record.get('county', '未知縣市'),
                        'latitude': latitude,
                        'longitude': longitude,
                        'aqi': aqi_value,
                        'pm25': record.get('pm2.5', ''),
                        'pm10': record.get('pm10', ''),
                        'o3': record.get('o3', ''),
                        'update_time': record.get('datacreationdate', datetime.now().strftime('%Y-%m-%d %H:%M'))
                    })
                except (ValueError, KeyError) as e:
                    print(f"解析測站資料時發生錯誤: {e}")
                    continue
            
            print(f"成功獲取 {len(aqi_data)} 筆AQI測站資料")
            return aqi_data if aqi_data else self.create_sample_aqi_data()
            
        except requests.exceptions.RequestException as e:
            print(f"API請求失敗: {e}，使用模擬資料")
            return self.create_sample_aqi_data()
        except Exception as e:
            print(f"解析AQI資料時發生錯誤: {e}，使用模擬資料")
            return self.create_sample_aqi_data()
    
    def load_shelter_data(self, csv_path):
        """載入避難收容處所資料"""
        try:
            df = pd.read_csv(csv_path, encoding='utf-8')
            print(f"成功載入 {len(df)} 筆避難收容處所資料")
            
            # 檢查必要欄位
            required_columns = ['經度', '緯度']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                print(f"缺少必要欄位: {missing_columns}")
                return None
            
            # 處理is_indoor欄位
            if 'is_indoor' not in df.columns:
                print("警告：缺少is_indoor欄位，嘗試從室內欄位推斷...")
                if '室內' in df.columns:
                    df['is_indoor'] = df['室內'].apply(lambda x: True if x == '是' else False)
                else:
                    print("無法推斷is_indoor欄位，預設為False")
                    df['is_indoor'] = False
            
            # 過濾無效座標
            valid_coords = df.dropna(subset=['經度', '緯度'])
            print(f"有效座標資料: {len(valid_coords)} 筆")
            
            return valid_coords
            
        except Exception as e:
            print(f"載入避難收容處所資料時發生錯誤: {e}")
            return None
    
    def create_shelter_popup(self, row):
        """建立避難收容處所彈出視窗內容"""
        is_indoor = row.get('is_indoor', False)
        
        popup_html = f"""
        <div style="font-family: Arial, sans-serif; width: 300px;">
            <h4 style="margin: 0 0 10px 0; color: #333;">
                {'🏢' if is_indoor else '🏕️'} {row.get('避難收容處所名稱', '未知')}
            </h4>
            <p style="margin: 5px 0;"><strong>類型:</strong> {'室內' if is_indoor else '室外'}避難所</p>
            <p style="margin: 5px 0;"><strong>地址:</strong> {row.get('避難收容處所地址', '未知')}</p>
            <p style="margin: 5px 0;"><strong>縣市鄉鎮:</strong> {row.get('縣市及鄉鎮市區', '未知')} {row.get('村里', '')}</p>
            <p style="margin: 5px 0;"><strong>預計收容人數:</strong> {row.get('預計收容人數', '未知')}</p>
            <p style="margin: 5px 0;"><strong>適用災害類別:</strong> {row.get('適用災害類別', '未知')}</p>
            <p style="margin: 5px 0;"><strong>適合避難弱者安置:</strong> {'是' if row.get('適合避難弱者安置', False) else '否'}</p>
            <p style="margin: 5px 0;"><strong>管理人:</strong> {row.get('管理人姓名', '未知')} ({row.get('管理人電話', '未知')})</p>
            <p style="margin: 5px 0; font-size: 12px; color: #666;"><strong>座標:</strong> ({row['緯度']:.6f}, {row['經度']:.6f})</p>
        </div>
        """
        
        return popup_html
    
    def create_aqi_popup(self, station_data):
        """建立AQI測站彈出視窗內容（簡化格式）"""
        aqi = station_data.get('aqi', '無資料')
        county = station_data.get('county', '未知縣市')
        color = self.get_aqi_color(aqi if isinstance(aqi, (int, float)) else None)
        level = self.get_aqi_level(aqi if isinstance(aqi, (int, float)) else None)
        
        popup_html = f"""
        <div style="font-family: Arial, sans-serif; width: 220px;">
            <h4 style="margin: 0 0 8px 0; color: #333;">🌫️ {station_data.get('station_name', '未知測站')}</h4>
            <p style="margin: 4px 0;"><strong>所在地:</strong> {county}</p>
            <p style="margin: 4px 0;"><strong>即時AQI:</strong> <span style="font-size: 20px; font-weight: bold; color: {color};">{aqi}</span></p>
            <p style="margin: 4px 0;"><strong>空氣品質:</strong> <span style="color: {color};">{level}</span></p>
            <p style="margin: 4px 0; font-size: 12px; color: #666;"><strong>更新時間:</strong> {station_data.get('update_time', '未知')}</p>
        </div>
        """
        
        return popup_html
    
    def create_sample_aqi_data(self):
        """建立模擬AQI測站資料（用於示範）"""
        # 台灣主要城市座標
        cities = [
            {'name': '台北', 'lat': 25.0330, 'lon': 121.5654},
            {'name': '新北', 'lat': 25.0173, 'lon': 121.4663},
            {'name': '桃園', 'lat': 24.9936, 'lon': 121.3009},
            {'name': '台中', 'lat': 24.1477, 'lon': 120.6736},
            {'name': '台南', 'lat': 22.9999, 'lon': 120.2269},
            {'name': '高雄', 'lat': 22.6203, 'lon': 120.3137},
            {'name': '基隆', 'lat': 25.1276, 'lon': 121.7392},
            {'name': '新竹', 'lat': 24.8138, 'lon': 120.9675},
            {'name': '嘉義', 'lat': 23.4801, 'lon': 120.4491},
            {'name': '宜蘭', 'lat': 24.7701, 'lon': 121.7326},
            {'name': '花蓮', 'lat': 23.8225, 'lon': 121.6032},
            {'name': '台東', 'lat': 22.7560, 'lon': 121.1606},
            {'name': '屏東', 'lat': 22.6828, 'lon': 120.4879},
            {'name': '彰化', 'lat': 24.0776, 'lon': 120.5449},
            {'name': '南投', 'lat': 23.9172, 'lon': 120.6839},
            {'name': '雲林', 'lat': 23.6994, 'lon': 120.4349},
            {'name': '苗栗', 'lat': 24.4894, 'lon': 120.8213},
            {'name': '林口', 'lat': 25.0699, 'lon': 121.3514}  # 林口測站
        ]
        
        aqi_data = []
        for city in cities:
            # 模擬AQI數值
            base_aqi = np.random.randint(20, 120)
            aqi = base_aqi if city['name'] != '林口' else 150  # 林口站設為150
            
            aqi_data.append({
                'station_name': f"{city['name']}測站",
                'county': city['name'],
                'latitude': city['lat'],
                'longitude': city['lon'],
                'aqi': aqi,
                'pm25': np.random.randint(10, 80),
                'pm10': np.random.randint(20, 120),
                'o3': np.random.randint(20, 100),
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M')
            })
        
        return aqi_data
    
    def create_combined_map(self, shelter_data, aqi_data=None, output_file=None):
        """建立AQI測站與避難收容處所的結合地圖"""
        
        # 如果沒有AQI資料，使用模擬資料
        if aqi_data is None:
            print("未提供AQI資料，使用模擬資料進行示範...")
            aqi_data = self.create_sample_aqi_data()
        
        # 計算地圖中心點
        all_lats = [row['緯度'] for _, row in shelter_data.iterrows()]
        all_lons = [row['經度'] for _, row in shelter_data.iterrows()]
        
        if aqi_data:
            all_lats.extend([station['latitude'] for station in aqi_data])
            all_lons.extend([station['longitude'] for station in aqi_data])
        
        center_lat = sum(all_lats) / len(all_lats)
        center_lon = sum(all_lons) / len(all_lons)
        
        # 建立地圖
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # 加入AQI色階圖例（簡化三色）
        aqi_colormap = cm.LinearColormap(
            colors=[self.aqi_colors['good'], self.aqi_colors['moderate'], self.aqi_colors['unhealthy']],
            vmin=0,
            vmax=150,
            caption='空氣品質指數 (AQI)'
        )
        aqi_colormap.add_to(m)
        
        # 圖層A: AQI測站
        aqi_layer = folium.FeatureGroup(name='AQI測站')
        for station in aqi_data:
            aqi = station.get('aqi')
            color = self.get_aqi_color(aqi)
            
            # AQI測標記
            aqi_marker = folium.CircleMarker(
                location=[station['latitude'], station['longitude']],
                radius=12,
                popup=folium.Popup(self.create_aqi_popup(station), max_width=300),
                color='black',
                weight=2,
                fillColor=color,
                fillOpacity=0.8
            )
            aqi_layer.add_child(aqi_marker)
        
        # 圖層B: 避難收容處所
        shelter_layer = folium.FeatureGroup(name='避難收容處所')
        for idx, row in shelter_data.iterrows():
            is_indoor = row.get('is_indoor', False)
            
            # 根據室內室外決定圖標和顏色
            if is_indoor:
                # 室內避難所 - 正方形
                marker_color = '#0066CC'
                marker_size = 8
                # 使用正方形符號
                square_marker = folium.RegularPolygonMarker(
                    location=[row['緯度'], row['經度']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=4,  # 正方形
                    radius=marker_size,
                    rotation=45,  # 旋轉45度使其看起來像正方形
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"室內避難所: {row.get('避難收容處所名稱', '未知')}"
                )
                shelter_layer.add_child(square_marker)
            else:
                # 室外避難所 - 三角形
                marker_color = '#FF6600'
                marker_size = 8
                # 使用三角形符號
                triangle_marker = folium.RegularPolygonMarker(
                    location=[row['緯度'], row['經度']],
                    popup=folium.Popup(self.create_shelter_popup(row), max_width=350),
                    number_of_sides=3,  # 三角形
                    radius=marker_size,
                    rotation=0,
                    color='black',
                    weight=2,
                    fillColor=marker_color,
                    fillOpacity=0.8,
                    tooltip=f"室外避難所: {row.get('避難收容處所名稱', '未知')}"
                )
                shelter_layer.add_child(triangle_marker)
        
        # 加入圖層到地圖
        m.add_child(aqi_layer)
        m.add_child(shelter_layer)
        
        # 加入圖層控制
        folium.LayerControl().add_to(m)
        
        # 加入統計資訊（調整位置避免遮擋AQI bar）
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
        
        # 按照良好、普通、不健康的順序排列
        aqi_order = ['良好', '普通', '不健康', '無資料']
        
        stats_html = f"""
        <div style="position: fixed; 
                    top: 80px; right: 10px; width: 280px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:12px; padding: 10px; box-shadow: 3px 3px 3px rgba(0,0,0,0.3);">
        <h4 style="margin: 0 0 10px 0; color: #333;">📊 統計資訊</h4>
        
        <h5 style="margin: 5px 0; color: #0066CC;">🟦 避難收容處所</h5>
        <p style="margin: 2px 0;">■ 室內: {shelter_stats['indoor']} 處</p>
        <p style="margin: 2px 0;">▲ 室外: {shelter_stats['outdoor']} 處</p>
        <p style="margin: 2px 0;">總計: {shelter_stats['total']} 處</p>
        
        <h5 style="margin: 8px 0 5px 0; color: #FF6600;">🌫️ AQI測站</h5>
        """
        
        # 按照指定順序顯示AQI等級
        for level in aqi_order:
            if level in aqi_stats:
                color = self.get_aqi_color(50 if level == '良好' else 100 if level == '普通' else 150)
                stats_html += f'<p style="margin: 2px 0;"><span style="color: {color};">●</span> {level}: {aqi_stats[level]} 站</p>'
        
        if 'total' in aqi_stats:
            stats_html += f'<p style="margin: 2px 0; font-weight: bold;">總計: {aqi_stats["total"]} 站</p>'
        
        stats_html += '</div>'
        
        m.get_root().html.add_child(folium.Element(stats_html))
        
        # 儲存地圖
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/shelter_aqi_map_{timestamp}.html"
        
        m.save(output_file)
        print(f"地圖已儲存至: {output_file}")
        
        return output_file
    
    def generate_analysis_report(self, shelter_data, aqi_data=None, output_file=None):
        """生成分析報告"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/analysis_report_{timestamp}.md"
        
        report_content = f"""
# AQI避難收容處所分析報告

## 分析概述
- 分析時間: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- 避難收容處所數量: {len(shelter_data)}
- AQI測站數量: {len(aqi_data) if aqi_data else 0}

## 避難收容處所統計
- 室內避難所: {len(shelter_data[shelter_data['is_indoor'] == True])} 處
- 室外避難所: {len(shelter_data[shelter_data['is_indoor'] == False])} 處

## AQI測站統計
"""
        
        if aqi_data:
            aqi_levels = [self.get_aqi_level(station['aqi']) for station in aqi_data]
            for level in set(aqi_levels):
                count = aqi_levels.count(level)
                report_content += f"- {level}: {count} 站\n"
        
        report_content += f"""
## 技術說明
1. 使用環境部API獲取即時AQI資料
2. 使用Haversine公式計算距離
3. 林口站AQI模擬為150（情境模擬）
4. 風險評估考量室內外差異

## 生成檔案
- 視覺化地圖: shelter_aqi_map_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html
- 分析結果: shelter_aqi_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv
"""
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"分析報告已儲存至: {output_file}")
        return output_file

def main():
    """主程式"""
    print("開始執行AQI避難收容處所情境模擬與風險分析...")
    
    try:
        # 初始化分析器
        analyzer = ShelterAQIAnalysis()
        
        # 載入避難收容處所資料
        print("\n正在載入避難收容處所資料...")
        shelter_data = analyzer.load_shelter_data('data/shelters_cleaned.csv')
        
        if shelter_data is None:
            print("載入避難收容處所資料失敗")
            return
        
        # 獲取真實AQI資料
        print("\n正在獲取環境部AQI資料...")
        aqi_data = analyzer.fetch_epa_aqi_data()
        
        # 情境模擬：將林口站AQI設為150
        aqi_data = analyzer.simulate_lingkou_aqi(aqi_data)
        
        # 連結避難所到最近AQI測站並進行風險分析
        print("\n正在進行風險分析...")
        shelter_analysis = analyzer.link_shelters_to_aqi_stations(shelter_data, aqi_data)
        
        # 儲存分析結果
        print("\n正在儲存分析結果...")
        analysis_file = analyzer.save_shelter_aqi_analysis(shelter_analysis)
        
        # 建立前一版地圖（正方形/三角形/圓形）
        print("\n正在建立地圖...")
        map_file = analyzer.create_combined_map(shelter_data, aqi_data)
        
        # 生成分析報告
        print("\n正在生成分析報告...")
        report_file = analyzer.generate_analysis_report(shelter_data, aqi_data)
        
        print(f"\n=== 情境模擬與風險分析完成 ===")
        print(f"地圖: {map_file}")
        print(f"分析結果CSV: {analysis_file}")
        print(f"分析報告: {report_file}")
        print("\n可以在瀏覽器中開啟HTML檔案查看地圖")
        print("提示：右上角可開關AQI測站和避難收容處所圖層")
        
    except Exception as e:
        print(f"程式執行發生錯誤: {e}")

if __name__ == "__main__":
    main()
