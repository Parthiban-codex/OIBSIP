import os
import re
import threading
import tkinter as tk
from datetime import datetime, timezone
from io import BytesIO

import requests
from PIL import Image, ImageTk

API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
BASE = "https://api.openweathermap.org/data/2.5"
ICON_URL = "https://openweathermap.org/img/wn/{}@2x.png"


class WeatherError(Exception):
    pass


def api_get(url, params, as_json=True):
    try:
        resp = requests.get(url, params=params, timeout=10)
    except requests.exceptions.Timeout:
        raise WeatherError("Network timeout. Please try again.")
    except requests.exceptions.ConnectionError:
        raise WeatherError("Network error. Check your internet connection.")
    if resp.status_code == 401:
        raise WeatherError("Invalid API key (new keys can take ~2 hours to activate).")
    if resp.status_code == 404:
        raise WeatherError("City not found.")
    if resp.status_code != 200:
        raise WeatherError(f"API error (HTTP {resp.status_code}).")
    return resp.json() if as_json else resp.content


def location_params(text):
    if re.fullmatch(r"\d{3,10}(,[A-Za-z]{2})?", text):
        return {"zip": text if "," in text else text + ",US"}
    return {"q": text}


def local_time(ts, tz_offset):
    return datetime.fromtimestamp(ts + tz_offset, tz=timezone.utc)


class WeatherApp:
    def __init__(self, root):
        self.root = root
        root.title("Weather App")
        root.geometry("560x640")
        self.unit = "C"
        self.data = None
        self.photos = {}

        top = tk.Frame(root, pady=10)
        top.pack(fill="x", padx=10)
        self.city_var = tk.StringVar()
        entry = tk.Entry(top, textvariable=self.city_var, font=("Arial", 13))
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda e: self.get_weather())
        tk.Button(top, text="Get Weather", command=self.get_weather).pack(side="left", padx=4)
        tk.Button(top, text="📍 Detect", command=self.detect_location).pack(side="left")

        self.unit_btn = tk.Button(root, text="Switch to °F", command=self.toggle_unit)
        self.unit_btn.pack(anchor="e", padx=10)

        self.error_var = tk.StringVar()
        tk.Label(root, textvariable=self.error_var, fg="red").pack()

        self.result = tk.LabelFrame(root, text="Current weather", padx=10, pady=10)
        self.result.pack(fill="x", padx=10, pady=5)
        self.hourly = tk.LabelFrame(root, text="Next 6 hours", padx=10, pady=8)
        self.hourly.pack(fill="x", padx=10, pady=5)
        self.daily = tk.LabelFrame(root, text="Next 5 days", padx=10, pady=8)
        self.daily.pack(fill="x", padx=10, pady=5)


    def get_weather(self, text=None):
        text = (text or self.city_var.get()).strip()
        if not text:
            self.error_var.set("Please enter a city name or ZIP code.")
            return
        if not API_KEY:
            self.error_var.set("Set OPENWEATHER_API_KEY environment variable first.")
            return
        self.error_var.set("Loading...")
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def detect_location(self):
        self.error_var.set("Detecting location...")

        def work():
            try:
                info = api_get("https://ipinfo.io/json", {})
                city = info.get("city")
                if not city:
                    raise WeatherError("Could not detect location.")
                self.root.after(0, lambda: (self.city_var.set(city), self.get_weather(city)))
            except WeatherError as e:
                self.root.after(0, lambda: self.error_var.set(str(e)))

        threading.Thread(target=work, daemon=True).start()

    def toggle_unit(self):
        self.unit = "F" if self.unit == "C" else "C"
        self.unit_btn.config(text="Switch to °C" if self.unit == "F" else "Switch to °F")
        if self.data:
            self.render()


    def _worker(self, text):
        try:
            p = location_params(text)
            p.update({"appid": API_KEY, "units": "metric"})
            current = api_get(f"{BASE}/weather", p)
            forecast = api_get(f"{BASE}/forecast", p)
            codes = {current["weather"][0]["icon"]}
            codes |= {i["weather"][0]["icon"] for i in forecast["list"]}
            icons = {}
            for code in codes:
                raw = api_get(ICON_URL.format(code), {}, as_json=False)
                icons[code] = Image.open(BytesIO(raw)).convert("RGBA")
            self.data = {"current": current, "forecast": forecast, "icons": icons}
            self.root.after(0, self.render)
        except WeatherError as e:
            self.root.after(0, lambda: self.error_var.set(str(e)))
        except Exception as e:
            self.root.after(0, lambda: self.error_var.set(f"Unexpected error: {e}"))


    def temp(self, c):
        return f"{c:.0f}°C" if self.unit == "C" else f"{c * 9 / 5 + 32:.0f}°F"

    def icon(self, code, size):
        key = (code, size)
        if key not in self.photos:
            img = self.data["icons"][code].resize((size, size))
            self.photos[key] = ImageTk.PhotoImage(img)
        return self.photos[key]

    @staticmethod
    def clear(frame):
        for w in frame.winfo_children():
            w.destroy()

    def render(self):
        self.error_var.set("")
        cur, fc = self.data["current"], self.data["forecast"]
        tz = fc["city"].get("timezone", 0)


        self.clear(self.result)
        w = cur["weather"][0]
        tk.Label(self.result, image=self.icon(w["icon"], 80)).grid(row=0, column=0, rowspan=4)
        tk.Label(self.result, text=f"{cur['name']}, {cur['sys'].get('country', '')}",
                 font=("Arial", 15, "bold")).grid(row=0, column=1, sticky="w", padx=10)
        tk.Label(self.result, text=f"{self.temp(cur['main']['temp'])}  •  {w['description'].title()}",
                 font=("Arial", 12)).grid(row=1, column=1, sticky="w", padx=10)
        tk.Label(self.result, text=f"Humidity: {cur['main']['humidity']}%").grid(row=2, column=1, sticky="w", padx=10)
        tk.Label(self.result, text=f"Wind: {cur['wind']['speed']} m/s").grid(row=3, column=1, sticky="w", padx=10)


        self.clear(self.hourly)
        for i, item in enumerate(fc["list"][:2]):
            col = tk.Frame(self.hourly)
            col.grid(row=0, column=i, padx=20)
            tk.Label(col, text=local_time(item["dt"], tz).strftime("%H:%M")).pack()
            tk.Label(col, image=self.icon(item["weather"][0]["icon"], 50)).pack()
            tk.Label(col, text=self.temp(item["main"]["temp"])).pack()


        self.clear(self.daily)
        days = {}
        for item in fc["list"]:
            d = local_time(item["dt"], tz)
            days.setdefault(d.date(), []).append((d, item))
        today = local_time(datetime.now(timezone.utc).timestamp(), tz).date()
        dates = [d for d in sorted(days) if d != today][:5]
        for i, d in enumerate(dates):
            entries = days[d]
            lo = min(e["main"]["temp_min"] for _, e in entries)
            hi = max(e["main"]["temp_max"] for _, e in entries)
            mid = min(entries, key=lambda x: abs(x[0].hour - 12))[1]
            col = tk.Frame(self.daily)
            col.grid(row=0, column=i, padx=8)
            tk.Label(col, text=d.strftime("%a")).pack()
            tk.Label(col, image=self.icon(mid["weather"][0]["icon"], 45)).pack()
            tk.Label(col, text=f"{self.temp(hi)} / {self.temp(lo)}", font=("Arial", 9)).pack()


if __name__ == "__main__":
    root = tk.Tk()
    WeatherApp(root)
    root.mainloop()