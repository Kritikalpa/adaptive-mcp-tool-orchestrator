# backend/main.py
import asyncio
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Import our engine and registry
import backend.mcp_tools.local_tools 
from backend.graph_engine.graph import app_engine
from backend.mcp_tools.registry import hybrid_registry

load_dotenv()

# --- 1. Lifespan Manager (Startup/Shutdown) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Starting Server...")
    print("🔌 Connecting to External MCP Servers...")
    # Spin up our mock weather server in the background
    await hybrid_registry.connect_mcp_server(
        server_name="WeatherApp",
        command=sys.executable, 
        args=["mock_external_server.py"]
    )
    yield
    print("🛑 Shutting down. Cleaning up connections...")
    await hybrid_registry.cleanup()

# --- 2. FastAPI Setup ---
app = FastAPI(lifespan=lifespan)

# Allow React to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 3. WebSocket Endpoint for Live Graph Streaming ---
@app.websocket("/ws/chat")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("✅ Frontend connected via WebSocket.")
    
    try:
        while True:
            # Wait for user message from React
            data = await websocket.receive_json()
            user_input = data.get("message")
            
            initial_state = {
                "user_input": user_input,
                "plan": [],
                "execution_results": [],
                "error": "",
                "is_approved": False,
                "feedback": "",
                "revision_count": 0
            }
            
            # --- THE MAGIC: Stream LangGraph State Live ---
            # .astream() yields the state after EVERY node finishes!
            async for output in app_engine.astream(initial_state):
                # 'output' is a dict where the key is the node name (e.g., {"planner": {...state...}})
                for node_name, state_update in output.items():
                    print(f"Graph reached node: {node_name}")
                    
                    # Send the current node and its output to the frontend
                    await websocket.send_json({
                        "node": node_name,
                        "state_update": state_update
                    })
                    
                    # Small delay so the UI animation looks cool
                    await asyncio.sleep(0.5)
            
            # Tell frontend we are done
            await websocket.send_json({"node": "end", "status": "complete"})
            
    except WebSocketDisconnect:
        print("❌ Frontend disconnected.")
    except Exception as e:
        print(f"⚠️ WebSocket Error: {str(e)}")
        await websocket.send_json({"error": str(e)})

# --- 4. Standard REST Endpoint (Optional, for simple testing) ---
@app.get("/")
def read_root():
    return {"status": "Adaptive MCP Server is running live."}