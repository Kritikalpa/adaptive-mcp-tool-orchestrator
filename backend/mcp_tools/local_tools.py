# backend/mcp_tools/local_tools.py
from .registry import hybrid_registry
import json
import os

MEMORY_FILE = "experience_memory.json"

# Ensure the memory file exists
if not os.path.exists(MEMORY_FILE):
    with open(MEMORY_FILE, "w") as f:
        json.dump(["Experience: Always check weather APIs for timeout requirements."], f)

async def retrieve_experience(task_description: str) -> str:
    """Mock Vector DB retrieval for past experiences."""
    # In a real app, we'd use ChromaDB/Pinecone to find the most semantically similar memory.
    # For now, we return all memories.
    with open(MEMORY_FILE, "r") as f:
        memories = json.load(f)
    
    if not memories:
        return "No past experiences found."
    
    return "\n".join([f"- {m}" for m in memories])

async def store_experience(lesson: str) -> str:
    """Stores a newly learned lesson into memory."""
    with open(MEMORY_FILE, "r") as f:
        memories = json.load(f)
        
    memories.append(lesson)
    
    with open(MEMORY_FILE, "w") as f:
        json.dump(memories, f, indent=2)
        
    return "Memory successfully stored."

hybrid_registry.register_local_tool(
    name="retrieve_experience",
    description="Searches memory for past lessons learned about similar tasks.",
    func=retrieve_experience,
    schema={
        "type": "object",
        "properties": {"task_description": {"type": "string"}},
        "required": ["task_description"]
    }
)

# Register the new storage tool!
hybrid_registry.register_local_tool(
    name="store_experience",
    description="Saves a critical lesson learned from a tool failure into permanent memory.",
    func=store_experience,
    schema={
        "type": "object",
        "properties": {"lesson": {"type": "string"}},
        "required": ["lesson"]
    }
)