from __future__ import annotations

import datetime as dt
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field


WEATHER_CODES = {0:"clear",1:"mostly clear",2:"partly cloudy",3:"overcast",45:"foggy",48:"foggy",51:"light drizzle",53:"drizzle",55:"heavy drizzle",61:"light rain",63:"rain",65:"heavy rain",71:"light snow",73:"snow",75:"heavy snow",80:"rain showers",81:"rain showers",82:"heavy showers",95:"thunderstorms"}


@dataclass
class WeatherResolver:
    timeout: float = 4.0
    cache: dict[str, tuple[float, dict]] = field(default_factory=dict)

    def resolve(self, message: str) -> dict:
        location = self._location(message)
        if not location:
            return {}
        if os.getenv("FASHION_AGENT_ALLOW_LOCATION_WEATHER") != "1":
            return {"location":location,"available":False,"permission_required":True}
        cached = self.cache.get(location.lower())
        if cached and time.time()-cached[0] < 900:
            return cached[1]
        try:
            geo = self._json("https://geocoding-api.open-meteo.com/v1/search?"+urllib.parse.urlencode({"name":location,"count":1,"language":"en","format":"json"}))
            place=(geo.get("results") or [])[0]
            params={"latitude":place["latitude"],"longitude":place["longitude"],"current":"temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m","hourly":"temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m","temperature_unit":"fahrenheit","wind_speed_unit":"mph","forecast_days":2,"timezone":"auto"}
            forecast=self._json("https://api.open-meteo.com/v1/forecast?"+urllib.parse.urlencode(params))
            result=self._conditions(place,forecast,"tonig" in message.lower() or "later" in message.lower())
            self.cache[location.lower()]=(time.time(),result)
            return result
        except (OSError,KeyError,IndexError,ValueError,json.JSONDecodeError):
            return {"location":location,"available":False}

    def _json(self,url):
        req=urllib.request.Request(url,headers={"User-Agent":"fashion-agent-neat-v2/1.0"})
        with urllib.request.urlopen(req,timeout=self.timeout) as response:return json.loads(response.read())

    @staticmethod
    def _location(message):
        match=re.search(r"\b(?:in|near|at)\s+([A-Za-z][A-Za-z .'-]{1,45}?)(?=\s*(?:,|\.|\?|!|$|\b(?:and|for|with|on|under|where)\b))",message,re.I)
        return match.group(1).strip() if match else None

    @staticmethod
    def _conditions(place,forecast,evening):
        data=forecast["current"];label="current"
        if evening:
            hourly=forecast["hourly"];now=dt.datetime.fromisoformat(forecast["current"]["time"]);target=now.replace(hour=20,minute=0)
            if target<now:target+=dt.timedelta(days=1)
            index=min(range(len(hourly["time"])),key=lambda i:abs(dt.datetime.fromisoformat(hourly["time"][i])-target))
            data={key:hourly[key][index] for key in ("temperature_2m","apparent_temperature","weather_code","wind_speed_10m")};data["precipitation_probability"]=hourly["precipitation_probability"][index];label="evening forecast"
        return {"available":True,"location":f'{place["name"]}, {place.get("admin1",place.get("country",""))}',"period":label,"temperature_f":round(data["temperature_2m"]),"feels_like_f":round(data["apparent_temperature"]),"condition":WEATHER_CODES.get(data["weather_code"],"mixed conditions"),"wind_mph":round(data["wind_speed_10m"]),"precipitation_probability":data.get("precipitation_probability")}
