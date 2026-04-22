# 🤖 Adaptive MCP Tool Orchestrator

> **A self-correcting AI orchestration engine built on the Model Context Protocol (MCP).** It uses a LangGraph state machine to plan, critique, and execute dynamic tool chains across multiple external servers — featuring an "Experience Memory" loop to learn from API failures and a real-time React Flow WebSocket UI to visualize the agent's internal reasoning DAG.

---

## ✨ Key Features

| Feature                              | Description                                                                                         |
| ------------------------------------ | --------------------------------------------------------------------------------------------------- |
| 🧠 **LangGraph State Machine**       | A 4-node DAG (`planner → critic → executor → reflection`) that orchestrates all reasoning           |
| 🔄 **Self-Correcting Plans**         | The Critic node rejects bad plans and feeds back to the Planner — up to 3 revision cycles           |
| 🧩 **Hybrid Tool Registry**          | Seamlessly routes calls between local Python tools and remote MCP servers                           |
| 💡 **Experience Memory**             | A persistent JSON store that captures lessons from API failures so the agent never repeats mistakes |
| 📡 **Real-Time WebSocket Streaming** | Every state transition in LangGraph is streamed live to the frontend via `astream()`                |
| 🌐 **Live Reasoning DAG**            | React Flow renders the agent's internal graph with animated node highlights as it executes          |
| 🔌 **External MCP Servers**          | Connects to third-party tool servers at startup via the MCP Stdio transport protocol                |

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (Vite + React)               │
│   ┌──────────────┐   WebSocket   ┌───────────────────────┐  │
│   │  Chat Input  │ ◄──────────── │   Live Graph (React   │  │
│   │  (User Query)│               │       Flow)           │  │
│   └──────┬───────┘               └───────────────────────┘  │
│          │ ws://localhost:8000/ws/chat                       │
└──────────┼──────────────────────────────────────────────────┘
           │
┌──────────▼──────────────────────────────────────────────────┐
│                     Backend (FastAPI + LangGraph)            │
│                                                              │
│   ┌──────────────────────────────────────────────────────┐  │
│   │                   LangGraph Engine                   │  │
│   │                                                      │  │
│   │   [planner] ──► [critic] ──► [executor] ──► [reflection]│
│   │       ▲              │                               │  │
│   │       └──────────────┘ (reject loop, max 3x)        │  │
│   └──────────────────────────────────────────────────────┘  │
│                                                              │
│   ┌──────────────────────────────────────────────────────┐  │
│   │               Hybrid Tool Registry                   │  │
│   │   ┌──────────────────┐  ┌──────────────────────┐    │  │
│   │   │   Local Tools    │  │  Remote MCP Servers  │    │  │
│   │   │ retrieve_experience│  │  WeatherApp (Stdio) │    │  │
│   │   │ store_experience │  │  (get_weather)       │    │  │
│   │   └──────────────────┘  └──────────────────────┘    │  │
│   └──────────────────────────────────────────────────────┘  │
│                                                              │
│   ┌──────────────────────────────────────────────────────┐  │
│   │           Experience Memory (experience_memory.json) │  │
│   └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## 🗂️ Project Structure

```
adaptive-mcp-server/
├── backend/
│   ├── main.py                    # FastAPI app, WebSocket endpoint, lifespan startup
│   ├── graph_engine/
│   │   ├── state.py               # AgentState TypedDict schema
│   │   ├── nodes.py               # All 4 LangGraph node functions
│   │   └── graph.py               # StateGraph definition, edges, and compilation
│   └── mcp_tools/
│       ├── registry.py            # HybridToolRegistry (local + MCP routing)
│       └── local_tools.py         # Experience memory tools (retrieve & store)
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx                # Root component: WebSocket logic, layout
│   │   ├── components/
│   │   │   └── LiveGraph.tsx      # React Flow graph with animated active nodes
│   │   ├── index.css              # Global styles (Tailwind v4)
│   │   └── main.tsx               # React entry point
│   ├── package.json
│   └── vite.config.ts
│
├── mock_external_server.py        # Standalone MCP server exposing get_weather tool
├── experience_memory.json         # Persistent flat-file memory store
├── test_engine.py                 # CLI test harness for the LangGraph engine
└── .env                           # GOOGLE_API_KEY and other secrets
```

---

## ⚙️ Backend

### Tech Stack

| Library                      | Purpose                                                      |
| ---------------------------- | ------------------------------------------------------------ |
| **FastAPI**                  | ASGI web framework; hosts the WebSocket and REST endpoints   |
| **LangGraph**                | State machine engine that orchestrates the agent nodes       |
| **LangChain (Google GenAI)** | Gemini model integration with structured output (Pydantic)   |
| **MCP SDK**                  | Client for connecting to external MCP tool servers via Stdio |
| **Uvicorn**                  | ASGI server to run the FastAPI app                           |
| **python-dotenv**            | Loads `GOOGLE_API_KEY` from `.env`                           |

---

### The LangGraph State Machine

The agent's "brain" is a compiled `StateGraph` defined in `graph_engine/graph.py`. Every node reads from and writes to a shared `AgentState`.

#### `AgentState` (`state.py`)

```python
class AgentState(TypedDict):
    user_input: str          # The raw query from the user
    plan: List[PlanStep]     # Ordered list of tool calls to make
    execution_results: List[str]  # Logs of tool outputs (SUCCESS / FAILED)
    final_response: str      # Summary for the user
    error: str               # Propagated error messages
    is_approved: bool        # Critic's verdict on the current plan
    feedback: str            # Critic's rejection reason (fed back to Planner)
    revision_count: int      # Guard against infinite planner ↔ critic loops
```

#### Graph Topology

```
[START]
   │
   ▼
[planner] ──────────────────────────────────────► [critic]
   ▲                                                  │
   │                  is_approved=False               │
   └──────────── (if revision_count < 3) ◄───────────┘
                                                       │
                        is_approved=True               │
                   ┌───────────────────────────────────┘
                   ▼
             [executor]
                   │
                   ▼
            [reflection]
                   │
                   ▼
               [END]
```

---

### Node Descriptions

#### 🧠 `planner_node`

- Calls **Gemini** with a system prompt that dynamically injects the full list of available tool schemas from the `HybridToolRegistry`.
- Uses **structured output** (`PlanModel`) to guarantee a valid JSON plan (list of `{tool_name, tool_args, rationale}` steps).
- If `feedback` exists in state, it appends the Critic's rejection reason to the prompt so Gemini can self-correct.
- Increments `revision_count` to prevent infinite loops.

#### 🔍 `critic_node`

- Calls **Gemini** with a strict evaluation prompt comparing the user's request against the proposed plan.
- Uses structured output (`CriticResponseModel`) → `{is_approved: bool, feedback: str}`.
- **Rejection rules**: missing steps, unnecessary tools, or a plan that doesn't logically reach the user's goal.
- Writes `is_approved` and `feedback` back to state; the graph's conditional edge reads `is_approved` to decide the next node.

#### ⚙️ `executor_node`

- Iterates through every step in `plan`.
- For each step, calls `hybrid_registry.execute_tool(tool_name, args)` which transparently routes to either a local Python function or a remote MCP server session.
- Tags each result as `[tool_name SUCCESS]` or `[tool_name FAILED]` and appends it to `execution_results`.

#### 💡 `reflection_node`

- Scans `execution_results` for any `FAILED` entries.
- For each failure, calls Gemini to extract a concise, 1-sentence lesson (e.g., _"Never call get_weather for Paris because its API is permanently offline."_).
- Persists the lesson by calling the local `store_experience` tool → writes to `experience_memory.json`.

---

### Hybrid Tool Registry (`mcp_tools/registry.py`)

The `HybridToolRegistry` is the central routing layer. It maintains three maps:

| Map                | Contents                                                       |
| ------------------ | -------------------------------------------------------------- |
| `local_tools`      | `{tool_name → Python callable}`                                |
| `mcp_sessions`     | `{server_name → MCP ClientSession}`                            |
| `tool_routing_map` | `{tool_name → "local" or "server_name"}`                       |
| `tool_schemas`     | Flat list of all tool schemas injected into the Planner prompt |

**Connecting a remote MCP server** (`connect_mcp_server`):

1. Opens a Stdio transport to the child process via `mcp.client.stdio.stdio_client`.
2. Starts an `mcp.ClientSession` and calls `session.initialize()`.
3. Calls `session.list_tools()` to dynamically discover all tools and registers them.

**Executing a tool** (`execute_tool`):

- Looks up the tool's source in `tool_routing_map`.
- **Local**: calls the Python function directly (supports both `async` and `sync`).
- **Remote**: calls `session.call_tool(name, args)` and extracts text from the MCP content blocks.

---

### Local Tools (`mcp_tools/local_tools.py`)

| Tool                                    | Description                                                                           |
| --------------------------------------- | ------------------------------------------------------------------------------------- |
| `retrieve_experience(task_description)` | Reads all lessons from `experience_memory.json` and returns them (mock vector search) |
| `store_experience(lesson)`              | Appends a new lesson to `experience_memory.json`                                      |

> **Production note:** `retrieve_experience` currently returns all memories. In a production system, replace this with a vector database (ChromaDB, Pinecone) queried by semantic similarity to `task_description`.

---

### Mock External MCP Server (`mock_external_server.py`)

A standalone MCP server built with `FastMCP`. It exposes one tool:

| Tool                     | Behavior                                                                                                                                                      |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `get_weather(city: str)` | Returns weather for New York, London, Tokyo. Raises `ValueError` for Paris (simulates a real API failure so the Reflection node has something to learn from). |

The server is launched as a **child process** at FastAPI startup (via `lifespan`) using the Stdio transport, which is the standard MCP connection mechanism.

---

### FastAPI & WebSocket (`main.py`)

- **`/ws/chat`** (WebSocket): Accepts a JSON payload `{"message": "..."}`, initializes `AgentState`, and runs `app_engine.astream(initial_state)`.
  - `astream()` yields a dict `{node_name: state_update}` after each node completes.
  - Each update is immediately forwarded to the frontend over the WebSocket, with a 0.5 s delay for visual effect.
  - When the graph ends, sends `{"node": "end", "status": "complete"}`.
- **`GET /`**: Simple health-check endpoint.

---

### Setup & Running the Backend

#### 1. Prerequisites

- Python 3.10+
- A Google AI API Key (for Gemini access)

#### 2. Install dependencies

```bash
cd adaptive-mcp-server
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install fastapi uvicorn langgraph langchain-google-genai mcp python-dotenv pydantic
```

#### 3. Configure environment

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_google_api_key_here
```

#### 4. Start the server

```bash
uvicorn backend.main:app --reload
```

The backend will be available at `http://localhost:8000`. On startup it will:

- Register the local Experience Memory tools.
- Spawn `mock_external_server.py` as a child process and connect to it via MCP Stdio.

#### 5. Test without the frontend (optional)

```bash
python test_engine.py
```

---

## 🖥️ Frontend

### Tech Stack

| Library           | Version | Purpose                                                |
| ----------------- | ------- | ------------------------------------------------------ |
| **React**         | 19      | UI framework                                           |
| **TypeScript**    | 6       | Type-safe component development                        |
| **Vite**          | 8       | Build tool and dev server (HMR)                        |
| **@xyflow/react** | 12      | React Flow — renders the live reasoning DAG            |
| **Tailwind CSS**  | v4      | Utility-first styling (via `@tailwindcss/vite` plugin) |
| **lucide-react**  | 1.8     | Icon set (Send, Terminal)                              |

---

### Application Layout

The UI is a split-panel interface:

```
┌──────────────────────────────────┬─────────────────────┐
│          LEFT PANEL (2/3)        │   RIGHT PANEL (1/3) │
│                                  │                     │
│   [ Chat Input ────────── Send ] │  ⬛ Engine Telemetry │
│                                  │                     │
│   ┌──────────────────────────┐   │   Log entries       │
│   │   Live Orchestration     │   │   (color coded):    │
│   │   Graph (React Flow)     │   │   ✅ green           │
│   │                          │   │   ❌ red             │
│   │  [planner]→[critic]→     │   │   ⚙️ neutral         │
│   │  [executor]→[reflection] │   │                     │
│   │                          │   │   Current Plan      │
│   │  ⬤ active node glows     │   │   Context (Steps)   │
│   └──────────────────────────┘   │                     │
└──────────────────────────────────┴─────────────────────┘
```

---

### Component Breakdown

#### `App.tsx` — Root Component

**State managed:**

| State        | Type             | Purpose                                          |
| ------------ | ---------------- | ------------------------------------------------ |
| `input`      | `string`         | Controlled value of the text input               |
| `activeNode` | `string \| null` | Name of the currently executing graph node       |
| `logs`       | `string[]`       | Ordered list of telemetry messages               |
| `plan`       | `any[]`          | Latest plan steps received from the Planner node |

**WebSocket lifecycle:**

- On mount (`useEffect`), opens a `WebSocket` to `ws://localhost:8000/ws/chat`.
- `onmessage` handler:
  - Updates `activeNode` (drives graph highlighting in `LiveGraph`).
  - On `planner` message → updates `plan` state and logs step count.
  - On `critic` message → logs approval or rejection feedback.
  - On `executor` message → logs each tool's `SUCCESS`/`FAILED` result.
  - On `node === "end"` → clears `activeNode`, logs completion.
- On unmount, closes the socket cleanly.

**Send flow:**

1. User types a query and presses Enter or clicks Send.
2. `logs` and `plan` are reset; `activeNode` is set to `"user"`.
3. `ws.current.send(JSON.stringify({ message: input }))` dispatches to the backend.

---

#### `LiveGraph` Component

Built with **React Flow** (`@xyflow/react`). It renders the static graph topology and highlights the currently active node by applying a custom CSS class based on the `activeNode` prop passed from `App.tsx`.

**Node layout:**

```
[planner] ──► [critic] ──► [executor] ──► [reflection]
```

The active node is animated (e.g., glowing border, pulsing effect) to give a real-time sense of where the agent is in its reasoning cycle.

---

### Setup & Running the Frontend

#### 1. Prerequisites

- Node.js 18+
- npm 9+

#### 2. Install dependencies

```bash
cd adaptive-mcp-server/frontend
npm install
```

#### 3. Start dev server

```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`.

> **Note:** The backend must be running at `http://localhost:8000` before using the UI, as the WebSocket connection is established on component mount.

---

## 🚀 Running the Full Stack

Open two terminal windows from the project root:

**Terminal 1 — Backend:**

```bash
source venv/bin/activate
uvicorn backend.main:app --reload
```

**Terminal 2 — Frontend:**

```bash
cd frontend
npm run dev
```

Then open `http://localhost:5173` in your browser and type a query like:

```
Search memory for past experiences, then check the weather in London and Tokyo.
```

Watch the graph nodes light up in sequence as the agent plans, critiques, executes, and reflects.

---

## 🧪 How the Experience Memory Loop Works

This is the system's most novel feature. Here's the end-to-end cycle:

```
1. User asks: "Get the weather in Paris."

2. Planner generates plan:
   [retrieve_experience] → [get_weather(city="Paris")]

3. Critic approves the plan.

4. Executor runs:
   - retrieve_experience → returns stored warnings
   - get_weather("Paris") → ❌ FAILS (API offline)

5. Reflection node detects the failure, asks Gemini to extract a lesson:
   💡 "Never call get_weather for Paris because its weather station is permanently offline."

6. Lesson is written to experience_memory.json.

7. Next time the user asks about Paris:
   - retrieve_experience returns the stored warning.
   - The Planner reads this and avoids calling get_weather("Paris").
   ✅ The agent has learned from its mistake.
```

---

## 🔑 Environment Variables

| Variable         | Required | Description                               |
| ---------------- | -------- | ----------------------------------------- |
| `GOOGLE_API_KEY` | ✅ Yes   | API key for Gemini (via Google AI Studio) |

---

## 📈 Future Improvements

- **Vector Memory**: Replace `experience_memory.json` with ChromaDB or Pinecone for semantic similarity retrieval
- **Multiple MCP Servers**: Connect additional third-party MCP servers (Slack, linear, GitHub) at startup
- **Persistent Graph History**: Store past reasoning DAGs in a database for audit trails
- **Auth & Multi-Tenancy**: Add user sessions so each user has an isolated memory store
- **Production CORS**: Lock `allow_origins` in `main.py` to the deployed frontend URL

---
