import os
import asyncio
import requests
import logging
from datetime import datetime
from dotenv import load_dotenv
from langchain.tools import tool

# Load environment variables
load_dotenv()

# Logging settings
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@tool
async def google_search(query: str) -> str:
    """
    Searches Google and returns the top 3 results with titles and brief descriptions.
    Links are not provided for natural speech output.

    Args:
        query (str): The search query provided by the user.

    Returns:
        str: Summary of top 3 results with titles and descriptions.
    """

    logger.info(f"Search query received: {query}")

    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    # Check if required API keys exist
    if not api_key or not search_engine_id:
        missing = []
        if not api_key:
            missing.append("GOOGLE_SEARCH_API_KEY")
        if not search_engine_id:
            missing.append("SEARCH_ENGINE_ID")
        logger.error(f"Missing environment variables: {', '.join(missing)}")
        return f"❌ Missing environment variables: {', '.join(missing)}"

    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": api_key,
        "cx": search_engine_id,
        "q": query,
        "num": 3
    }

    try:
        logger.info("Sending request to Google Custom Search API...")
        response = await asyncio.to_thread(
            requests.get, url, params=params, timeout=10
        )
        response.raise_for_status()
    except requests.exceptions.Timeout:
        logger.error("Google API took too long to respond.")
        return "❌ Google API timeout. Please try again."
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return f"❌ Google Search API error: {e}"

    data = response.json()
    results = data.get("items", [])

    if not results:
        logger.info("No results found.")
        return "❌ Sorry, no results found."

    # Build a speakable summary
    formatted = "Here are the top 3 results:\n"
    for i, item in enumerate(results, start=1):
        title = item.get("title", "No Title")
        snippet = item.get("snippet", "").strip()
        formatted += f"{i}. {title} — {snippet}\n\n"

    logger.info("Search completed successfully.")
    return formatted.strip()


@tool
async def get_current_datetime() -> str:
    """
    Returns the current date and time.
    Use this tool when the user asks for 'time', 'date', or 'what day is it?'.

    Returns:
        str: e.g., "26 October 2025, 11:35 AM"
    """

    now = datetime.now()
    formatted = now.strftime("%d %B %Y, %I:%M %p")
    logger.info(f"Current date and time sent: {formatted}")
    return f"Current time is {formatted}."
