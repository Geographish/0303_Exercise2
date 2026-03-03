#!/usr/bin/env python3

import os
from datetime import datetime

import pandas as pd
import requests
from dotenv import load_dotenv
from geopy.distance import geodesic
from pyproj import Transformer
import folium

load_dotenv()


class CoordinateComparisonPyproj:
    def __init__(self):
        self.api_key = os.getenv("CWA_API_KEY")
        self.base_url = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
        self.dataset_id = "O-A0003-001"

        if not self.api_key:
            raise ValueError("CWA_API_KEY not found in environment variables")

        self.twd67_to_wgs84 = Transformer.from_crs("EPSG:4272", "EPSG:4326", always_xy=True)

    def fetch_weather_data(self):
        url = f"{self.base_url}/{self.dataset_id}"
        params = {
            "Authorization": self.api_key,
            "format": "JSON",
        }

        response = requests.get(url, params=params, timeout=60)
        response.raise_for_status()
        return response.json()

    def parse_coordinate_data(self, data):
        if not data or "records" not in data:
            return None

        stations = []
        records = data["records"]["Station"]

        for record in records:
            try:
                coords = record["GeoInfo"]["Coordinates"]
                twd67_coords = next(c for c in coords if c.get("CoordinateName") == "TWD67")
                wgs84_coords = next(c for c in coords if c.get("CoordinateName") == "WGS84")

                twd67_lat = float(twd67_coords["StationLatitude"])
                twd67_lon = float(twd67_coords["StationLongitude"])
                api_wgs84_lat = float(wgs84_coords["StationLatitude"])
                api_wgs84_lon = float(wgs84_coords["StationLongitude"])

                conv_lon, conv_lat = self.twd67_to_wgs84.transform(twd67_lon, twd67_lat)

                wrong_distance_m = geodesic((twd67_lat, twd67_lon), (api_wgs84_lat, api_wgs84_lon)).meters
                converted_distance_m = geodesic((conv_lat, conv_lon), (api_wgs84_lat, api_wgs84_lon)).meters

                stations.append(
                    {
                        "station_id": record["StationId"],
                        "station_name": record["StationName"],
                        "location": record["GeoInfo"]["CountyName"] + record["GeoInfo"]["TownName"],
                        "observation_time": record["ObsTime"]["DateTime"],
                        "temperature": float(record["WeatherElement"]["AirTemperature"]) if record["WeatherElement"]["AirTemperature"] else None,
                        "twd67_latitude": twd67_lat,
                        "twd67_longitude": twd67_lon,
                        "api_wgs84_latitude": api_wgs84_lat,
                        "api_wgs84_longitude": api_wgs84_lon,
                        "twd67_converted_wgs84_latitude": float(conv_lat),
                        "twd67_converted_wgs84_longitude": float(conv_lon),
                        "distance_wrong_assumption_m": float(wrong_distance_m),
                        "distance_after_pyproj_m": float(converted_distance_m),
                    }
                )
            except Exception as e:
                print(f"解析站點資料時發生錯誤 {record.get('StationId', 'Unknown')}: {e}")
                continue

        return stations

    def distance_stats(self, stations, key):
        vals = [s[key] for s in stations if s.get(key) is not None]
        if not vals:
            return None

        vals_sorted = sorted(vals)
        mid = len(vals_sorted) // 2
        median = vals_sorted[mid] if len(vals_sorted) % 2 == 1 else (vals_sorted[mid - 1] + vals_sorted[mid]) / 2

        max_val = max(vals)
        min_val = min(vals)

        return {
            "count": len(vals),
            "max": max_val,
            "min": min_val,
            "avg": sum(vals) / len(vals),
            "median": median,
            "max_station": next(s for s in stations if s.get(key) == max_val),
            "min_station": next(s for s in stations if s.get(key) == min_val),
        }

    def create_map(self, stations, filename=None):
        if not stations:
            return None

        lats = [s["api_wgs84_latitude"] for s in stations]
        lons = [s["api_wgs84_longitude"] for s in stations]
        center_lat = sum(lats) / len(lats)
        center_lon = sum(lons) / len(lons)

        m = folium.Map(location=[center_lat, center_lon], zoom_start=8)

        fg_api = folium.FeatureGroup(name="API WGS84", show=True)
        fg_conv = folium.FeatureGroup(name="TWD67→WGS84 (pyproj)", show=True)
        fg_wrong = folium.FeatureGroup(name="TWD67 當作 WGS84 (錯誤示範)", show=False)

        for s in stations:
            api_lat = s["api_wgs84_latitude"]
            api_lon = s["api_wgs84_longitude"]
            conv_lat = s["twd67_converted_wgs84_latitude"]
            conv_lon = s["twd67_converted_wgs84_longitude"]
            twd67_lat = s["twd67_latitude"]
            twd67_lon = s["twd67_longitude"]

            popup_api = (
                f"API WGS84<br>{s['station_name']}<br>"
                f"pyproj 後差距: {s['distance_after_pyproj_m']:.2f} m<br>"
                f"錯誤假設差距: {s['distance_wrong_assumption_m']:.1f} m"
            )

            folium.CircleMarker(
                location=[api_lat, api_lon],
                radius=3,
                color="blue",
                fill=True,
                fillColor="blue",
                fillOpacity=0.8,
                popup=popup_api,
                tooltip=f"API WGS84: {s['station_name']}",
            ).add_to(fg_api)

            folium.CircleMarker(
                location=[conv_lat, conv_lon],
                radius=3,
                color="purple",
                fill=True,
                fillColor="purple",
                fillOpacity=0.8,
                popup=f"TWD67→WGS84 (pyproj)<br>{s['station_name']}<br>差距: {s['distance_after_pyproj_m']:.2f} m",
                tooltip=f"pyproj: {s['station_name']}",
            ).add_to(fg_conv)

            folium.CircleMarker(
                location=[twd67_lat, twd67_lon],
                radius=3,
                color="red",
                fill=True,
                fillColor="red",
                fillOpacity=0.6,
                popup=f"TWD67 當作 WGS84 (錯誤)<br>{s['station_name']}<br>差距: {s['distance_wrong_assumption_m']:.1f} m",
                tooltip=f"錯誤示範: {s['station_name']}",
            ).add_to(fg_wrong)

        fg_api.add_to(m)
        fg_conv.add_to(m)
        fg_wrong.add_to(m)

        folium.LayerControl(collapsed=False).add_to(m)

        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/coordinate_pyproj_compare_map_{ts}.html"

        m.save(filename)
        return filename

    def save_csv(self, stations, filename=None):
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/coordinate_pyproj_compare_{ts}.csv"

        df = pd.DataFrame(stations)
        df.to_csv(filename, index=False, encoding="utf-8-sig")
        return filename


def main():
    print("開始使用 pyproj 進行 TWD67→WGS84 轉換並比對...")

    os.makedirs("outputs", exist_ok=True)

    tool = CoordinateComparisonPyproj()
    raw = tool.fetch_weather_data()
    stations = tool.parse_coordinate_data(raw)

    if not stations:
        print("沒有取得任何測站資料")
        return

    stats_wrong = tool.distance_stats(stations, "distance_wrong_assumption_m")
    stats_conv = tool.distance_stats(stations, "distance_after_pyproj_m")

    print("\n=== 距離差異統計（單位：公尺）===")
    print(f"測站數: {len(stations)}")

    if stats_wrong:
        print("\n[錯誤假設：把 TWD67 當作 WGS84]")
        print(f"平均: {stats_wrong['avg']:.1f}  中位數: {stats_wrong['median']:.1f}")
        print(f"最小: {stats_wrong['min']:.1f} ({stats_wrong['min_station']['station_name']})")
        print(f"最大: {stats_wrong['max']:.1f} ({stats_wrong['max_station']['station_name']})")

    if stats_conv:
        print("\n[正確轉換：TWD67→WGS84 (pyproj)]")
        print(f"平均: {stats_conv['avg']:.2f}  中位數: {stats_conv['median']:.2f}")
        print(f"最小: {stats_conv['min']:.2f} ({stats_conv['min_station']['station_name']})")
        print(f"最大: {stats_conv['max']:.2f} ({stats_conv['max_station']['station_name']})")

    csv_path = tool.save_csv(stations)
    map_path = tool.create_map(stations)

    print("\n=== 輸出檔案 ===")
    print(f"CSV: {csv_path}")
    print(f"Map: {map_path}")


if __name__ == "__main__":
    main()
