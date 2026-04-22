# mock_external_server.py
from mcp.server.fastmcp import FastMCP

# Initialize a standard MCP Server
mcp = FastMCP("ThirdPartyServices")

# Expose a tool to the MCP network
@mcp.tool()
def get_weather(city: str) -> str:
    """Fetch the current weather for a specific city."""
    if city == "Paris":
        raise ValueError("API Error: Paris weather station is permanently offline.")
    # Simulating an external API call
    weather_db = {
        "New York": "Cloudy, 15°C",
        "London": "Rainy, 10°C",
        "Tokyo": "Sunny, 22°C"
    }
    return weather_db.get(city, f"Weather data not found for {city}. Assume it is sunny.")

if __name__ == "__main__":
    # Runs the server using standard Input/Output (stdio) transport
    mcp.run()