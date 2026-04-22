# test_engine.py
import asyncio
import sys
from dotenv import load_dotenv

# Ensure local tools are registered
import backend.mcp_tools.local_tools 
from backend.graph_engine.graph import app_engine
from backend.mcp_tools.registry import hybrid_registry

load_dotenv()

async def run():
    print("🚀 Starting Meta-MCP Orchestrator Test...\n")
    
    # --- NEW: Connect to the 3rd Party Server ---
    print("Connecting to external MCP servers...")
    await hybrid_registry.connect_mcp_server(
        server_name="WeatherApp",
        command=sys.executable, # Command to run
        args=["mock_external_server.py"] # File to execute
    )
    print("Connections established.\n")
    
    initial_state = {
        "user_input": "Check the weather in Paris",
        "plan": [],
        "execution_results": [],
        "error": "",
        "is_approved": False,
        "feedback": "",
        "revision_count": 0
    }
    
    try:
        # Run the engine
        final_state = await app_engine.ainvoke(initial_state)
        
        print("\n📊 FINAL RESULTS:")
        for res in final_state["execution_results"]:
            print(res)
            
    finally:
        # ALWAYS clean up external MCP processes so they don't hang in the background!
        await hybrid_registry.cleanup()

if __name__ == "__main__":
    asyncio.run(run())