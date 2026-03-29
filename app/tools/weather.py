"""
Weather Service for JARVIS
Universal English Support
"""

import os
import requests
import logging
from dotenv import load_dotenv
from langchain.tools import tool
import asyncio

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def get_current_city():
    """
    Get current city from IP address.
    """
    try:
        response = await asyncio.to_thread(requests.get, "https://ipinfo.io", timeout=5)
        data = response.json()
        city = data.get("city", "Unknown")
        logger.info(f"📍 Detected city: {city}")
        return city
    except Exception as e:
        logger.error(f"Error getting city: {e}")
        return "Unknown"


@tool
async def get_weather(city: str = "") -> str:
    """
    Gives current weather information for a given city.
    If no city is provided, it will auto-detect based on IP address.

    Use this tool when the user asks about weather, rain, temperature, humidity, or wind.

    Example prompts:
    - "How's the weather today?"
    - "Tell weather in Hyderabad"
    - "Will it rain in Mumbai?"
    - "What's the temperature?"
    """

    api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        logger.error("OpenWeather API key missing")
        return "❌ OpenWeather API key not found in environment variables."

    # If no city provided, auto-detect
    if not city or city.strip() == "":
        logger.info("No city provided, auto-detecting...")
        city = await get_current_city()
        if city == "Unknown":
            return "❌ Could not detect city. Please provide a city name."

    logger.info(f"🌦️ Fetching weather for city: {city}")
    
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": city,
        "appid": api_key,
        "units": "metric"  # Celsius
    }

    try:
        response = await asyncio.to_thread(
            requests.get, 
            url, 
            params=params, 
            timeout=10
        )
        
        if response.status_code != 200:
            logger.error(f"OpenWeather API error: {response.status_code} - {response.text}")
            
            if response.status_code == 404:
                return f"❌ City '{city}' not found. Please check the city name."
            elif response.status_code == 401:
                return "❌ Invalid API key. Please verify your API key."
            else:
                return f"❌ Error fetching weather: {response.status_code}"

        data = response.json()
        
        # Extract weather information
        weather_desc = data["weather"][0]["description"].title()
        weather_main = data["weather"][0]["main"]
        temperature = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        humidity = data["main"]["humidity"]
        pressure = data["main"]["pressure"]
        wind_speed = data["wind"]["speed"]
        
        # Get location name
        location_name = data.get("name", city)
        country = data.get("sys", {}).get("country", "")
        
        # Optional: visibility and clouds
        visibility = data.get("visibility", 0) / 1000  # Convert to km
        clouds = data.get("clouds", {}).get("all", 0)
        
        # Build result message
        result = (
            f"🌍 Weather in {location_name}, {country}:\n\n"
            f"🌤️  Condition: {weather_desc}\n"
            f"🌡️  Temperature: {temperature}°C (Feels like: {feels_like}°C)\n"
            f"💧 Humidity: {humidity}%\n"
            f"🌬️  Wind Speed: {wind_speed} m/s\n"
            f"🔽 Pressure: {pressure} hPa\n"
        )
        
        # Add optional info if significant
        if visibility > 0:
            result += f"👁️  Visibility: {visibility:.1f} km\n"
        
        if clouds > 0:
            result += f"☁️  Cloud Coverage: {clouds}%\n"
        
        # Add contextual advice
        if temperature > 35:
            result += "\n🔥 Very hot! Stay hydrated."
        elif temperature < 10:
            result += "\n🥶 Cold! Wear warm clothes."
        
        if weather_main in ["Rain", "Drizzle", "Thunderstorm"]:
            result += "\n☔ It's raining. Take an umbrella!"
        
        if humidity > 80:
            result += "\n💦 High humidity."
        
        if wind_speed > 10:
            result += "\n💨 Windy conditions."
        
        logger.info(f"✅ Weather data fetched successfully for {city}")
        return result

    except requests.exceptions.Timeout:
        logger.error("Weather API request timeout")
        return "❌ Weather service timeout. Please try again."
    
    except requests.exceptions.ConnectionError:
        logger.error("No internet connection")
        return "❌ No internet connection. Please check your network."
    
    except KeyError as e:
        logger.error(f"Unexpected API response format: {e}")
        return "❌ Unexpected weather data format."
    
    except Exception as e:
        logger.exception(f"Error fetching weather: {e}")
        return f"❌ Error fetching weather information: {str(e)}"


# --- Additional weather tools ---

@tool
async def get_weather_forecast(city: str = "", days: int = 3) -> str:
    """
    Get weather forecast for upcoming days (requires paid OpenWeather API).
    
    Example prompts:
    - "What will the weather be tomorrow?"
    - "Tell weather for next 3 days"
    """
    
    # Note: This requires OpenWeather API paid plan
    # Free tier only supports current weather
    
    api_key = os.getenv("OPENWEATHER_API_KEY")
    
    if not api_key:
        return "❌ OpenWeather API key not found."
    
    if not city:
        city = await get_current_city()
    
    # This is a placeholder - implement if you have paid API
    return (f"ℹ️ Weather forecast feature coming soon.\n"
            f"   Free tier only supports current weather.")


# --- Testing ---