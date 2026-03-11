from flask import Flask, render_template, request
from geopy.geocoders import Nominatim
import requests

app = Flask(__name__)

API_KEY = "2de2659bc25428fdd9f1e7b995f6d40b"

# ----------------- Weather Function -----------------
def get_weather(lat, lon):
    try:
        url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
        response = requests.get(url, timeout=5)
        data = response.json()
        if "main" not in data:
            return None, None, None, None
        temp = data["main"]["temp"]
        humidity = data["main"]["humidity"]
        rainfall = data.get("rain", {}).get("1h", 0)
        location_name = data.get("name", "Unknown Location")
        return temp, humidity, rainfall, location_name
    except Exception as e:
        print("Weather API error:", e)
        return None, None, None, None

# ----------------- Home Page -----------------
@app.route("/")
def home():
    return render_template("index.html")

# ----------------- Crop Suitability -----------------
def crop_suitability(temp, rainfall, soil, season):
    crops = {"Rice": 0, "Cotton": 0, "Millet": 0, "Soybean": 0}
    
    # Temperature scoring
    if 25 <= temp <= 35:
        crops["Rice"] += 25
        crops["Cotton"] += 20
    elif 20 <= temp < 25:
        crops["Soybean"] += 25
        crops["Millet"] += 20
    else:
        crops["Millet"] += 25

    # Rainfall scoring
    if rainfall > 8:
        crops["Rice"] += 25
    elif 3 <= rainfall <= 8:
        crops["Soybean"] += 25
        crops["Cotton"] += 20
    else:
        crops["Millet"] += 25

    # Soil scoring
    if soil == "Black":
        crops["Cotton"] += 25
        crops["Soybean"] += 20
    elif soil == "Red":
        crops["Millet"] += 25
    else:
        crops["Rice"] += 25

    # Season scoring
    if season == "Kharif":
        crops["Rice"] += 25
        crops["Cotton"] += 20
    elif season == "Rabi":
        crops["Soybean"] += 25
    else:
        crops["Millet"] += 25

    return crops

# ----------------- Water Requirement Function -----------------
def water_need(temp, rainfall, crop):
    base_crop_water = {"Rice": 40, "Millet": 30, "Cotton": 35, "Soybean": 25}
    base = base_crop_water.get(crop, 30)
    if temp > 30:
        base += 5
    elif temp < 20:
        base -= 5
    base -= rainfall
    return max(round(base, 1), 0)

# ----------------- Predict Route -----------------
@app.route("/predict", methods=["POST"])
def predict():
    try:
        lat = float(request.form.get("lat"))
        lon = float(request.form.get("lon"))
        soil = request.form.get("soil")
        season = request.form.get("season")
    except:
        return "Invalid input. Please select a valid location."

    temp, humidity, rainfall, location_name = get_weather(lat, lon)
    if temp is None:
        return "Weather data not available for this location."

    # Climate risk assessment
    if rainfall > 10:
        risk = "Flood Risk"
    elif rainfall < 1:
        risk = "Drought Risk"
    elif temp > 35:
        risk = "High Heat Risk"
    elif temp > 28:
        risk = "Moderate"
    else:
        risk = "Low Risk"

    scores = crop_suitability(temp, rainfall, soil, season)
    sorted_crops = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    return render_template(
        "result.html",
        location=location_name,
        lat=lat,
        lon=lon,
        temp=round(temp,1),
        humidity=humidity,
        rainfall=rainfall,
        risk=risk,
        crops=sorted_crops,
        soil=soil,
        season=season
    )

# ----------------- Forecast Route -----------------
@app.route("/forecast", methods=["POST"])
def forecast():
    lat = request.form.get("lat", 20.5937)
    lon = request.form.get("lon", 78.9629)
    temp = request.form.get("temp", 0)
    humidity = request.form.get("humidity", 0)
    rainfall = request.form.get("rainfall", 0)

    try:
        url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
        response = requests.get(url, timeout=5)
        data = response.json()
    except:
        data = {"list": []}

    risks = []
    for item in data.get("list", [])[:10]:
        rain = item.get("rain", {}).get("3h", 0)
        t = item["main"]["temp"]
        if rain > 10:
            risks.append("⚠ Heavy rainfall expected")
        if t > 35:
            risks.append("⚠ Heat stress possible for crops")
    if not risks:
        risks.append("✅ No major climate risk expected")

    return render_template("forecast.html", risks=risks, temp=temp, humidity=humidity, rainfall=rainfall)

# ----------------- Pest Risk Route -----------------
@app.route("/pest", methods=["POST"])
def pest():
    temp = float(request.form.get("temp", 0))
    humidity = float(request.form.get("humidity", 0))
    rainfall = float(request.form.get("rainfall", 0))
    crop = request.form.get("crop", "Rice")
    fungal, insect = pest_risk(temp, humidity, rainfall, crop)
    return render_template("pest.html", fungal=fungal, insect=insect, crop=crop)

def pest_risk(temp, humidity, rainfall, crop):
    fungal_score = 0
    insect_score = 0
    if humidity > 80: fungal_score += 40
    elif humidity > 60: fungal_score += 20
    if rainfall > 8: fungal_score += 30
    if temp > 30: insect_score += 40
    elif temp > 25: insect_score += 25
    if rainfall < 1: insect_score += 30
    return fungal_score, insect_score

# ----------------- Water Requirement Page -----------------
@app.route("/water-requirement", methods=["POST"])
def water_requirement():
    lat = float(request.form.get("lat", 0))
    lon = float(request.form.get("lon", 0))
    temp = float(request.form.get("temp", 0))
    rainfall = float(request.form.get("rainfall", 0))
    crops = request.form.getlist("crops")
    water_requirements = {crop: water_need(temp, rainfall, crop) for crop in crops}
    return render_template(
        "water.html",
        lat=lat,
        lon=lon,
        temp=temp,
        rainfall=rainfall,
        water_requirements=water_requirements
    )

# ----------------- Voice Assistant -----------------
@app.route("/voice-query", methods=["POST"])
def voice_query():
    data = request.get_json()
    query = data.get("query", "").lower()
    lang = data.get("lang", "en-IN")
    try:
        lat = float(data.get("lat", 0))
        lon = float(data.get("lon", 0))
    except:
        lat, lon = 20.5937, 78.9629  # fallback
    soil = data.get("soil", "Loamy")
    season = data.get("season", "Kharif")

    temp, humidity, rainfall, location_name = get_weather(lat, lon)
    if temp is None:
        return {"answer": "Weather data not available for this location."}

    scores = crop_suitability(temp, rainfall, soil, season)
    sorted_crops = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    # Multilingual handling
    response = ""
    if lang.startswith("ta"):  # Tamil
        if "சிறந்த பயிர்" in query or "பயிர்" in query:
            top_crops = [crop for crop, score in sorted_crops[:3]]
            response = f"{location_name} இற்கான சிறந்த பயிர்கள்: {', '.join(top_crops)}."
        elif "நீர் தேவையை" in query or "நீர்மணி" in query:
            water_info = {crop: water_need(temp, rainfall, crop) for crop, score in sorted_crops}
            response = f"{location_name} இற்கான நீர் தேவைகள்: " + ", ".join(f"{c}: {w}mm/week" for c, w in water_info.items()) + "."
        else:
            response = "மன்னிக்கவும், நான் வெறும் சிறந்த பயிர்கள் மற்றும் நீர் தேவையை மட்டும் கூற முடியும்."
    elif lang.startswith("te"):  # Telugu
        if "ఉత్తమ పంట" in query or "పంట" in query:
            top_crops = [crop for crop, score in sorted_crops[:3]]
            response = f"{location_name} కి ఉత్తమ పంటలు: {', '.join(top_crops)}."
        elif "నీటి అవసరం" in query:
            water_info = {crop: water_need(temp, rainfall, crop) for crop, score in sorted_crops}
            response = f"{location_name}కి నీటి అవసరాలు: " + ", ".join(f"{c}: {w}mm/week" for c, w in water_info.items()) + "."
        else:
            response = "క్షమించండి, నేను ఉత్తమ పంటలు మరియు నీటి అవసరాలను మాత్రమే చెప్పగలను."
    elif lang.startswith("hi"):  # Hindi
        if "सर्वोत्तम फसल" in query or "फसल" in query:
            top_crops = [crop for crop, score in sorted_crops[:3]]
            response = f"{location_name} के लिए सर्वोत्तम फसलें: {', '.join(top_crops)}."
        elif "पानी की आवश्यकता" in query:
            water_info = {crop: water_need(temp, rainfall, crop) for crop, score in sorted_crops}
            response = f"{location_name} के लिए पानी की आवश्यकता: " + ", ".join(f"{c}: {w}mm/week" for c, w in water_info.items()) + "."
        else:
            response = "क्षमा करें, मैं केवल सर्वोत्तम फसल और पानी की आवश्यकता बता सकता हूँ।"
    else:  # English fallback
        if "best crop" in query or "which crop" in query:
            top_crops = [crop for crop, score in sorted_crops[:3]]
            response = f"For {location_name}, the best crops are: {', '.join(top_crops)}."
        elif "water requirement" in query or "water needed" in query:
            water_info = {crop: water_need(temp, rainfall, crop) for crop, score in sorted_crops}
            response = f"Water requirement for {location_name}: " + ", ".join(f"{c}: {w} mm/week" for c, w in water_info.items())
        else:
            response = "Sorry, I can only suggest best crops or water requirements."

    return {"answer": response}

# ----------------- Satellite View Route -----------------
@app.route("/satellite", methods=["GET"])
def satellite():
    try:
        lat = float(request.args.get("lat", 20.5937))
        lon = float(request.args.get("lon", 78.9629))
    except:
        lat, lon = 20.5937, 78.9629
    location = request.args.get("location", "Selected Area")
    return render_template("satellite.html", lat=lat, lon=lon, location=location)

# ----------------- Run App -----------------
if __name__ == "__main__":
    app.run(debug=True)