#!/usr/bin/env python3
"""
坐標系統比較分析腳本
比較 TWD67 和 WGS84 坐標系統在氣象站位置的差異
"""

import os
import requests
import json
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv
import folium
import math
from geopy.distance import geodesic

# 載入環境變數
load_dotenv()

class CoordinateComparison:
    def __init__(self):
        self.api_key = os.getenv('CWA_API_KEY')
        self.base_url = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
        self.dataset_id = "O-A0003-001"  # 自動氣象站觀測資料
        
        if not self.api_key:
            raise ValueError("CWA_API_KEY not found in environment variables")
    
    def fetch_weather_data(self):
        """獲取全台自動氣象站觀測資料"""
        url = f"{self.base_url}/{self.dataset_id}"
        params = {
            'Authorization': self.api_key,
            'format': 'JSON'
        }
        
        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"API 請求失敗: {e}")
            return None
    
    def parse_coordinate_data(self, data):
        """解析兩種坐標系統的數據"""
        if not data or 'records' not in data:
            return None
        
        stations = []
        records = data['records']['Station']
        
        for record in records:
            try:
                # 獲取 TWD67 坐標 (index 0)
                twd67_coords = record['GeoInfo']['Coordinates'][0]
                # 獲取 WGS84 坐標 (index 1)
                wgs84_coords = record['GeoInfo']['Coordinates'][1]
                
                station_info = {
                    'station_id': record['StationId'],
                    'station_name': record['StationName'],
                    'location': record['GeoInfo']['CountyName'] + record['GeoInfo']['TownName'],
                    'temperature': float(record['WeatherElement']['AirTemperature']) if record['WeatherElement']['AirTemperature'] else None,
                    'observation_time': record['ObsTime']['DateTime'],
                    
                    # TWD67 坐標 (假設為 WGS84 來處理)
                    'twd67_latitude': float(twd67_coords['StationLatitude']),
                    'twd67_longitude': float(twd67_coords['StationLongitude']),
                    
                    # WGS84 坐標
                    'wgs84_latitude': float(wgs84_coords['StationLatitude']),
                    'wgs84_longitude': float(wgs84_coords['StationLongitude']),
                }
                
                # 計算兩坐標系統之間的距離 (米)
                twd67_point = (station_info['twd67_latitude'], station_info['twd67_longitude'])
                wgs84_point = (station_info['wgs84_latitude'], station_info['wgs84_longitude'])
                distance = geodesic(twd67_point, wgs84_point).meters
                station_info['coordinate_distance_meters'] = distance
                
                stations.append(station_info)
                
            except (KeyError, ValueError, TypeError, IndexError) as e:
                print(f"解析站點資料時發生錯誤 {record.get('StationId', 'Unknown')}: {e}")
                continue
        
        return stations
    
    def calculate_distance_statistics(self, stations_data):
        """計算距離統計"""
        if not stations_data:
            return None
        
        distances = [s['coordinate_distance_meters'] for s in stations_data if s['coordinate_distance_meters'] is not None]
        
        if not distances:
            return None
        
        stats = {
            'total_stations': len(stations_data),
            'valid_distances': len(distances),
            'max_distance': max(distances),
            'min_distance': min(distances),
            'avg_distance': sum(distances) / len(distances),
            'median_distance': sorted(distances)[len(distances)//2],
            'max_distance_station': next(s for s in stations_data if s['coordinate_distance_meters'] == max(distances)),
            'min_distance_station': next(s for s in stations_data if s['coordinate_distance_meters'] == min(distances))
        }
        
        return stats
    
    def create_comparison_map(self, stations_data, filename=None):
        """創建坐標比較地圖"""
        if not stations_data:
            print("沒有資料可繪製")
            return
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/coordinate_comparison_map_{timestamp}.html"
        
        # 計算地圖中心點 (使用 WGS84 坐標)
        lats = [s['wgs84_latitude'] for s in stations_data if s['wgs84_latitude'] is not None]
        lons = [s['wgs84_longitude'] for s in stations_data if s['wgs84_longitude'] is not None]
        
        if not lats or not lons:
            print("沒有有效的坐標資料")
            return
        
        center_lat = sum(lats) / len(lats)
        center_lon = sum(lons) / len(lons)
        
        # 創建地圖
        m = folium.Map(location=[center_lat, center_lon], zoom_start=8)
        
        # 添加坐標點
        for station in stations_data:
            if station['twd67_latitude'] is None or station['wgs84_latitude'] is None:
                continue
            
            # TWD67 坐標點 (紅色)
            folium.CircleMarker(
                location=[station['twd67_latitude'], station['twd67_longitude']],
                radius=4,
                popup=f"TWD67<br>{station['station_name']}<br>距離差異: {station['coordinate_distance_meters']:.1f}m",
                tooltip=f"TWD67: {station['station_name']}",
                color='red',
                fill=True,
                fillColor='red'
            ).add_to(m)
            
            # WGS84 坐標點 (藍色)
            folium.CircleMarker(
                location=[station['wgs84_latitude'], station['wgs84_longitude']],
                radius=4,
                popup=f"WGS84<br>{station['station_name']}<br>距離差異: {station['coordinate_distance_meters']:.1f}m",
                tooltip=f"WGS84: {station['station_name']}",
                color='blue',
                fill=True,
                fillColor='blue'
            ).add_to(m)
            
            # 連接線 (如果距離小於某個閾值，避免地圖太混亂)
            if station['coordinate_distance_meters'] < 5000:  # 5km 以內才畫線
                folium.PolyLine(
                    locations=[
                        [station['twd67_latitude'], station['twd67_longitude']],
                        [station['wgs84_latitude'], station['wgs84_longitude']]
                    ],
                    color='green',
                    weight=1,
                    opacity=0.5,
                    popup=f"坐標差異: {station['coordinate_distance_meters']:.1f}m"
                ).add_to(m)
        
        # 添加圖例
        legend_html = '''
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 150px; height: 90px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 10px">
        <h4>坐標系統圖例</h4>
        <i class="fa fa-circle" style="color:red"></i> TWD67 坐標<br>
        <i class="fa fa-circle" style="color:blue"></i> WGS84 坐標<br>
        <i class="fa fa-minus" style="color:green"></i> 連接線
        </div>
        '''
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # 儲存地圖
        m.save(filename)
        print(f"坐標比較地圖已儲存至: {filename}")
        return filename
    
    def save_coordinate_data(self, stations_data, filename=None):
        """將坐標資料儲存為 CSV 檔案"""
        if not stations_data:
            print("沒有資料可儲存")
            return
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/coordinate_comparison_{timestamp}.csv"
        
        df = pd.DataFrame(stations_data)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"坐標比較資料已儲存至: {filename}")
        return filename

def main():
    """主程式"""
    print("開始進行坐標系統比較分析...")
    
    try:
        # 初始化比較分析器
        comparator = CoordinateComparison()
        
        # 獲取資料
        print("正在從 CWA API 獲取資料...")
        raw_data = comparator.fetch_weather_data()
        
        if raw_data:
            print("成功獲取資料，正在解析坐標資料...")
            
            # 解析坐標資料
            stations_data = comparator.parse_coordinate_data(raw_data)
            
            if stations_data:
                print(f"成功解析 {len(stations_data)} 個測站坐標資料")
                
                # 計算距離統計
                stats = comparator.calculate_distance_statistics(stations_data)
                if stats:
                    print("\n=== 坐標系統距離統計 ===")
                    print(f"總測站數: {stats['total_stations']}")
                    print(f"有效距離計算: {stats['valid_distances']}")
                    print(f"最大距離差異: {stats['max_distance']:.1f}m ({stats['max_distance_station']['station_name']})")
                    print(f"最小距離差異: {stats['min_distance']:.1f}m ({stats['min_distance_station']['station_name']})")
                    print(f"平均距離差異: {stats['avg_distance']:.1f}m")
                    print(f"中位數距離差異: {stats['median_distance']:.1f}m")
                
                # 儲存資料
                csv_file = comparator.save_coordinate_data(stations_data)
                
                # 創建比較地圖
                map_file = comparator.create_comparison_map(stations_data)
                
                # 顯示前5筆資料範例
                print("\n=== 前5筆測站坐標比較 ===")
                for i, station in enumerate(stations_data[:5]):
                    print(f"{i+1}. {station['station_name']} ({station['location']})")
                    print(f"   TWD67: ({station['twd67_latitude']:.6f}, {station['twd67_longitude']:.6f})")
                    print(f"   WGS84: ({station['wgs84_latitude']:.6f}, {station['wgs84_longitude']:.6f})")
                    print(f"   距離差異: {station['coordinate_distance_meters']:.1f}m")
                    print(f"   溫度: {station['temperature']}°C")
                    print()
                
            else:
                print("解析坐標資料失敗")
        else:
            print("獲取資料失敗")
            
    except Exception as e:
        print(f"程式執行發生錯誤: {e}")

if __name__ == "__main__":
    main()
