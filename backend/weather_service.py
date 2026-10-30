"""
Live Weather Telemetry Service for CityPulse
Fetches real-time atmospheric data for Delhi via Open-Meteo API.
Caches readings for 10 minutes to maintain sub-millisecond local responses.
Converts metrics into feature formats required by Random Forest & XGBoost.
"""

import time
import requests
from typing import Dict, Any

# Delhi Metropolitan Coordinates
DELHI_LAT = 28.6139
DELHI_LON = 77.2090
CACHE_TTL_SECONDS = 600  # 10 minutes

class LiveWeatherService:
    def __init__(self):
        self.last_fetch_time = 0
        self.cached_weather = None
        # Default baseline if network is temporarily unreachable
        self.default_weather = {
            'temperature_c': 24.5,
            'temperature_f': 76.1,
            'humidity_pct': 72.0,
            'precipitation_in': 0.0,
            'rain_mm': 0.0,
            'wind_speed_mph': 6.5,
            'visibility_miles': 3.5,
            'weather_code': 0,
            'description': 'Clear Sky / Mild Smog',
            'last_updated': 'Initial'
        }

    def get_current_weather(self) -> Dict[str, Any]:
        """
        Returns cached or freshly fetched weather telemetry for Delhi.
        """
        now = time.time()
        if self.cached_weather and (now - self.last_fetch_time) < CACHE_TTL_SECONDS:
            return self.cached_weather

        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={DELHI_LAT}&longitude={DELHI_LON}&"
                f"current=temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m,visibility,weather_code"
            )
            res = requests.get(url, timeout=4)
            if res.status_code == 200:
                data = res.json().get('current', {})
                temp_c = data.get('temperature_2m', 24.0)
                temp_f = round((temp_c * 9.0 / 5.0) + 32.0, 1)
                humidity = float(data.get('relative_humidity_2m', 70))
                precip_mm = float(data.get('precipitation', 0.0))
                precip_in = round(precip_mm / 25.4, 2)
                rain_mm = float(data.get('rain', 0.0))
                wind_kmh = float(data.get('wind_speed_10m', 8.0))
                wind_mph = round(wind_kmh / 1.60934, 1)
                vis_m = float(data.get('visibility', 5000.0))
                vis_miles = round(vis_m / 1609.34, 1)
                w_code = data.get('weather_code', 0)

                # Decode WMO weather code
                if precip_mm > 2.0 or rain_mm > 2.0:
                    desc = "Heavy Monsoon Rain"
                elif precip_mm > 0.1 or rain_mm > 0.1:
                    desc = "Light Rain / Wet Asphalt"
                elif vis_miles < 2.0:
                    desc = "Dense Winter Smog / Low Visibility"
                elif temp_c > 38.0:
                    desc = "Extreme Heatwave"
                else:
                    desc = "Moderate Clear Urban Sky"

                self.cached_weather = {
                    'temperature_c': round(temp_c, 1),
                    'temperature_f': temp_f,
                    'humidity_pct': humidity,
                    'precipitation_in': precip_in,
                    'rain_mm': rain_mm,
                    'wind_speed_mph': wind_mph,
                    'visibility_miles': vis_miles,
                    'weather_code': w_code,
                    'description': desc,
                    'last_updated': time.strftime("%H:%M:%S")
                }
                self.last_fetch_time = now
                print(f"[+] Live Delhi Weather updated: {temp_c}°C ({temp_f}°F), Humidity {humidity}%, Visibility {vis_miles}mi, Rain {rain_mm}mm ({desc})")
                return self.cached_weather
        except Exception as e:
            print(f"[!] Weather API fetch error: {e}. Using cached or fallback.")

        return self.cached_weather or self.default_weather

# Global singleton
weather_service = LiveWeatherService()
