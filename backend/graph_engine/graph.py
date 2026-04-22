# backend/graph_engine/graph.py
from langgraph.graph import StateGraph, END
from .state import AgentState
from .nodes import planner_node, critic_node, executor_node, reflection_node

workflow = StateGraph(AgentState)

# 1. Add Nodes
workflow.add_node("planner", planner_node)
workflow.add_node("critic", critic_node)
workflow.add_node("executor", executor_node)
workflow.add_node("reflection", reflection_node)

# 2. Define Conditional Routing Function
def should_execute(state: AgentState) -> str:
    """Decides where to go after the critic evaluates the plan."""
    # Prevent infinite loops (max 3 revisions)
    if state.get("revision_count", 0) > 1:
        print("\n⚠️ Max revisions reached. Forcing execution.")
        return "executor"
        
    if state.get("is_approved"):
        return "executor"
    else:
        return "planner"

# 3. Define Edges
workflow.set_entry_point("planner")
workflow.add_edge("planner", "critic")

# Add the conditional edge
workflow.add_conditional_edges(
    "critic",             # From this node
    should_execute,       # Run this function to decide
    {
        "executor": "executor", # If func returns "executor", go to executor
        "planner": "planner"    # If func returns "planner", go to planner
    }
)

workflow.add_edge("executor", "reflection")
workflow.add_edge("reflection", END)

app_engine = workflow.compile()