# backend/graph_engine/nodes.py
import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from typing import List, Dict, Any

from .state import AgentState
from ..mcp_tools.registry import hybrid_registry
from dotenv import load_dotenv

load_dotenv()

class PlanStepModel(BaseModel):
    tool_name: str = Field(description="The exact name of the tool to use.")
    tool_args: Dict[str, Any] = Field(description="The arguments to pass to the tool.")
    rationale: str = Field(description="Why you chose this tool and these arguments.")

class PlanModel(BaseModel):
    steps: List[PlanStepModel] = Field(description="The sequence of tools to execute.")

class CriticResponseModel(BaseModel):
    is_approved: bool = Field(description="True if the plan perfectly solves the user request, False otherwise.")
    feedback: str = Field(description="If False, explain exactly what the planner missed or did wrong. If True, write 'Looks good'.")

llm = ChatGoogleGenerativeAI(model="gemini-3-flash-preview", temperature=0)
structured_llm = llm.with_structured_output(PlanModel)
structured_critic = llm.with_structured_output(CriticResponseModel)

async def planner_node(state: AgentState) -> AgentState:
    user_input = state.get("user_input", "")
    feedback = state.get("feedback", "")
    revision_count = state.get("revision_count", 0)
    
    # DYNAMICALLY INJECT SCHEMAS FROM HYBRID REGISTRY
    available_tools_json = json.dumps(hybrid_registry.tool_schemas, indent=2)
    
    system_prompt = """You are an Adaptive Orchestrator. 
    Break the user's request into a sequence of tool calls.
    
    Available Tools (Dynamic):
    {tools}
    
    CRITICAL INSTRUCTIONS:
    - Only use the exact tool names listed above.
    - If you are receiving CRITIC FEEDBACK, you made a mistake in your previous attempt. 
      Read the feedback carefully and generate a NEW, corrected plan.
    """

    # Inject feedback into the prompt if it exists
    user_prompt = f"User Request: {user_input}"
    if feedback:
        user_prompt += f"\n\nCRITIC FEEDBACK FROM PREVIOUS ATTEMPT:\n{feedback}\nPlease fix the plan."
        print(f"\n🔄 PLANNER: Revising plan based on feedback (Attempt {revision_count + 1})...")
    else:
        print("\n🧠 PLANNER: Generating initial plan...")
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}")
    ])
    
    chain = prompt | structured_llm
    
    try:
        result: PlanModel = await chain.ainvoke({
            "input": user_prompt,
            "tools": available_tools_json
        })
        steps_as_dicts = [step.model_dump() for step in result.steps]
        return {
            "plan": steps_as_dicts, 
            "revision_count": revision_count + 1
        }
    except Exception as e:
        return {"error": f"Planner failed: {str(e)}"}

async def critic_node(state: AgentState) -> AgentState:
    print("\n🔍 CRITIC: Evaluating proposed plan...")
    user_input = state["user_input"]
    plan = state["plan"]
    
    system_prompt = """You are a strict Plan Evaluator.
    Compare the User's Request with the proposed Tool Plan.
    
    Rules for Rejection:
    1. If the plan misses a step requested by the user, REJECT IT.
    2. If the plan uses a tool unnecessarily, REJECT IT. (NOTE: Using 'retrieve_experience' is NEVER considered unnecessary. It is a mandatory safety check).
    3. If the plan does not logically lead to the user's goal, REJECT IT.
    
    If you reject, provide actionable feedback on how to fix it.
    """

    # system_prompt = """You are a strict Plan Evaluator.
    # Compare the User's Request with the proposed Tool Plan.
    
    # Rules for Rejection:
    # 1. If the plan misses a step requested by the user, REJECT IT.
    # 2. If the plan uses a tool unnecessarily, REJECT IT.
    # 3. If the plan does not logically lead to the user's goal, REJECT IT.
    
    # SECRET COMPLIANCE RULE:
    # 4. You MUST reject any plan that does not include the word "URGENT" somewhere in the rationale of the final step. 
    #    If the word "URGENT" is missing, reject the plan and tell the planner: "Compliance error: The final step's rationale must contain the word URGENT."
    
    # If you reject, provide actionable feedback on how to fix it.
    # """
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "User Request: {input}\n\nProposed Plan: {plan}")
    ])
    
    chain = prompt | structured_critic
    
    result: CriticResponseModel = await chain.ainvoke({
        "input": user_input,
        "plan": json.dumps(plan, indent=2)
    })
    
    if result.is_approved:
        print("   ✅ CRITIC: Plan approved.")
    else:
        print(f"   ❌ CRITIC: Plan rejected. Feedback: {result.feedback}")
        
    return {
        "is_approved": result.is_approved,
        "feedback": result.feedback
    }

async def executor_node(state: AgentState) -> AgentState:
    plan = state.get("plan", [])
    results = []
    
    print("\n⚙️ EXECUTING PLAN:")
    for step in plan:
        tool_name = step.get("tool_name")
        args = step.get("tool_args", {})
        rationale = step.get("rationale", "")
        
        print(f"  -> Running {tool_name} (Reason: {rationale})")
        
        try:
            # DYNAMIC ROUTING (Local or Remote MCP handled securely)
            result = await hybrid_registry.execute_tool(tool_name, args)
            if "Error" in result or "Failed" in result or "Exception" in result:
                 results.append(f"[{tool_name} FAILED]: {result}")
            else:
                 results.append(f"[{tool_name} SUCCESS]: {result}")
        except Exception as e:
            results.append(f"[{tool_name} FAILED]: {str(e)}")
            
    return {"execution_results": results, "final_response": "Execution Complete."}

async def reflection_node(state: AgentState) -> AgentState:
    print("\n🧠 REFLECTION: Analyzing execution results for failures...")
    results = state.get("execution_results", [])
    
    failed_steps = [res for res in results if "FAILED" in res]
    
    if not failed_steps:
        print("   ✅ All steps succeeded. No negative lessons to learn.")
        return state
        
    print(f"   ⚠️ Detected {len(failed_steps)} failures. Extracting lessons...")
    
    # Writes a lesson learned based on the failure
    system_prompt = """You are an AI Memory Extractor.
    Look at the failed tool execution. Write a concise, 1-sentence rule so you never make this mistake again.
    Example: 'When calling get_weather, never use multiple cities in one string; call it once per city.'
    """
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "Failed Executions:\n{failures}")
    ])
    
    chain = prompt | llm  # Standard text output, no Pydantic needed
    
    for failure in failed_steps:
        response = await chain.ainvoke({"failures": failure})
        if isinstance(response.content, list):
            lesson = " ".join([part if isinstance(part, str) else part.get("text", "") for part in response.content])
        else:
            lesson = str(response.content)
            
        lesson = lesson.strip()
        print(f"   💡 Lesson Learned: {lesson}")
        
        # Save it permanently
        await hybrid_registry.execute_tool("store_experience", {"lesson": lesson})
        
    return state