"""Planner Agent for autonomous task decomposition and document planning."""

from app.core.logger import logger
from app.core.prompts import PLANNER_SYSTEM_PROMPT
from app.llm.gemini import gemini_client, GeminiClient
from app.models.response import PlannerOutput, PlanTask


class PlannerAgent:
    """Agent responsible for understanding requests, identifying document type, and generating a TODO plan."""

    def __init__(self, llm_client: GeminiClient = None):
        self.llm = llm_client or gemini_client

    def create_plan(self, user_request: str) -> PlannerOutput:
        """Analyze natural language user request and produce a structured execution plan."""
        logger.info(f"🚀 [Planner Agent] Started planning for request: '{user_request[:60]}...'")

        prompt = f"User Request: {user_request}\nGenerate document type, title, assumptions, and execution tasks."
        
        try:
            json_dict = self.llm.generate_json(
                prompt=prompt,
                system_prompt=PLANNER_SYSTEM_PROMPT
            )
            
            # Map tasks into PlanTask models
            tasks_data = json_dict.get("tasks", [])
            tasks = []
            for idx, item in enumerate(tasks_data, start=1):
                tasks.append(
                    PlanTask(
                        task_id=item.get("task_id", idx),
                        section_title=item.get("section_title", f"Section {idx}"),
                        instruction=item.get("instruction", "Generate section content.")
                    )
                )

            plan = PlannerOutput(
                document_type=json_dict.get("document_type", "Project Proposal"),
                title=json_dict.get("title", f"Document for {user_request[:30]}"),
                assumptions=json_dict.get("assumptions", []),
                tasks=tasks
            )

            logger.info(f"✅ [Planner Agent] Completed plan generation. Type: '{plan.document_type}', Tasks: {len(plan.tasks)}, Assumptions: {len(plan.assumptions)}")
            return plan

        except Exception as e:
            logger.error(f"❌ [Planner Agent] Exception during planning: {e}. Falling back to default plan.")
            return PlannerOutput(
                document_type="Project Proposal",
                title=f"Project Proposal: {user_request[:30]}",
                assumptions=["Standard operational assumptions applied."],
                tasks=[
                    PlanTask(task_id=1, section_title="Executive Summary", instruction="Provide overview."),
                    PlanTask(task_id=2, section_title="Technical Scope", instruction="Detail scope."),
                    PlanTask(task_id=3, section_title="Implementation Timeline", instruction="Detail schedule.")
                ]
            )
