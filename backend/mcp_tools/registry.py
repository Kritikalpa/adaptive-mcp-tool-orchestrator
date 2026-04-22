# backend/mcp_tools/registry.py
from typing import Callable, Dict, Any, List
import inspect
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class HybridToolRegistry:
    def __init__(self):
        # Stores local python functions
        self.local_tools: Dict[str, Callable] = {}
        # Stores active MCP client sessions (e.g., {"sqlite": session})
        self.mcp_sessions: Dict[str, Any] = {}
        # Maps tool name to its source ("local" or "server_name")
        self.tool_routing_map: Dict[str, str] = {}
        # Unified schemas to feed to Gemini
        self.tool_schemas: List[Dict[str, Any]] = []

        # Manages background connections for external MCP servers
        self.exit_stack = AsyncExitStack()

    # ==========================================
    # 1. Register Local Tools
    # ==========================================
    def register_local_tool(self, name: str, description: str, func: Callable, schema: Dict[str, Any]):
        """Registers a custom Python function built into our server."""
        self.local_tools[name] = func
        self.tool_routing_map[name] = "local"
        self.tool_schemas.append({
            "name": name,
            "description": description,
            "parameters": schema
        })
        print(f"🔧 Registered Local Tool: {name}")

    # ==========================================
    # 2. Register Remote MCP Servers
    # ==========================================
    async def connect_mcp_server(self, server_name: str, command: str, args: List[str]):
        """Connects to a 3rd party MCP Server via Stdio and syncs its tools."""
        server_params = StdioServerParameters(command=command, args=args)
        
        try:
            # 1. Open the Stdio transport channel
            stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_params))
            read, write = stdio_transport
            
            # 2. Start the MCP Client Session
            session = await self.exit_stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            
            self.mcp_sessions[server_name] = session
            
            # 3. Ask the external server what tools it has!
            tools_response = await session.list_tools()
            
            for tool in tools_response.tools:
                self.tool_routing_map[tool.name] = server_name
                self.tool_schemas.append({
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })
                print(f"🔌 Connected MCP Tool: {tool.name} (from {server_name})")
                
        except Exception as e:
            print(f"❌ Failed to connect to MCP server '{server_name}': {e}")

    # ==========================================
    # 3. The Smart Executor
    # ==========================================
    async def execute_tool(self, tool_name: str, args: Dict[str, Any]) -> str:
        """Routes execution to either a local python function or remote MCP server."""
        source = self.tool_routing_map.get(tool_name)
        
        if not source:
            raise ValueError(f"Tool {tool_name} not found in registry.")

        if source == "local":
            # Run local Python function
            func = self.local_tools[tool_name]
            # Handle async vs sync local functions
            if inspect.iscoroutinefunction(func):
                return await func(**args)
            return func(**args)
        else:
            # Route to external MCP Server
            session = self.mcp_sessions[source]
            result = await session.call_tool(tool_name, arguments=args)
            # MCP returns a list of content blocks. We extract the text.
            return "\n".join([block.text for block in result.content if hasattr(block, 'text')])
            
    async def cleanup(self):
        """Closes all external MCP connections safely."""
        await self.exit_stack.aclose()

# Instantiate a global registry for our engine to use
hybrid_registry = HybridToolRegistry()