"""
JARVIS - Information Tools
Features: News Headlines, Jokes, Fun Facts
"""

from livekit.agents import function_tool
import logging
import asyncio
import aiohttp
import random

logger = logging.getLogger(__name__)

@function_tool(description="Get top news headlines. Optional: specify category (technology, business, sports).")
async def get_news(category: str = "general") -> str:
    """Fetches top news from a public API (NewsAPI or mock if key missing)."""
    # Note: Real news often requires an API key (e.g., NewsAPI.org). 
    # For a free/no-key solution, we can scrape Google News RSS or use a free public API.
    # Here using a robust RSS parser or a simple mock since we want 0 setup for user.
    # Let's use Google News RSS which is reliable and free.
    
    rss_url = f"https://news.google.com/rss/headlines/section/topic/{category.upper()}"
    if category.lower() == "general":
        rss_url = "https://news.google.com/rss"
        
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(rss_url) as response:
                if response.status != 200:
                    return "❌ Failed to fetch news."
                content = await response.text()
                
                # Simple parsing to avoid heavy soup dependency if possible, but regex works for RSS
                import re
                items = re.findall(r'<item>.*?</item>', content, re.DOTALL)
                headlines = []
                for item in items[:5]:
                    title_match = re.search(r'<title>(.*?)</title>', item)
                    if title_match:
                        headlines.append(f"- {title_match.group(1)}")
                
                if not headlines:
                    return "⚠️ No news found."
                
                return f"📰 Top Headlines ({category}):\n" + "\n".join(headlines)

    except Exception as e:
        logger.error(f"News fetch failed: {e}")
        return f"❌ Error fetching news: {e}"

@function_tool(description="Tell a joke or a fun fact.")
async def tell_joke(type: str = "joke") -> str:
    """Returns a random joke or fact."""
    type = type.lower()
    
    if "fact" in type:
        facts = [
            "Honey never spoils.",
            "Octopuses have three hearts.",
            "Bananas are berries, but strawberries aren't.",
            "The Eiffel Tower can be 15 cm taller during the summer.",
        ]
        return f"💡 Fact: {random.choice(facts)}"
    else:
        jokes = [
            "Why do programmers prefer dark mode? Because light attracts bugs.",
            "I told my computer I needed a break, and now it won't stop sending me Kit-Kats.",
            "Why did the Python programmer get rejected? He didn't know his classes.",
            "There are 10 types of people in the world: those who understand binary, and those who don't.",
        ]
        return f"😂 {random.choice(jokes)}"
