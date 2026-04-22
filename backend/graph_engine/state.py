from typing import List, TypedDict, Dict, Any

class PlanStep(TypedDict):
    tool_name: str
    tool_args: Dict[str, Any]
    rationale: str

class AgentState(TypedDict):
    user_input: str
    plan: List[PlanStep]         # The sequence of tools to run
    execution_results: List[str] # Logs of what happened
    final_response: str          # Final output to the user
    error: str                   # For future error handling
    is_approved: bool
    feedback: str
    revision_count: int  # Prevents infinite loops