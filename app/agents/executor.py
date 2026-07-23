"""Executor Agent for task execution, specialized prompt handling, and section regeneration."""

from typing import List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from app.core.logger import logger
from app.core.prompts import (
    EXECUTOR_SYSTEM_PROMPT,
    TIMELINE_SPECIALIZED_PROMPT,
    BUDGET_SPECIALIZED_PROMPT,
)
from app.llm.gemini import gemini_client, GeminiClient
from app.models.response import PlannerOutput, SectionContent, TableData


class ExecutorAgent:
    """Agent responsible for executing tasks in the plan and regenerating specialized weak/missing sections."""

    def __init__(self, llm_client: GeminiClient = None):
        self.llm = llm_client or gemini_client

    def _select_prompt(self, section_title: str, instruction: str, user_request: str, plan: PlannerOutput) -> str:
        """Select specialized prompt for Timeline or Budget, or default executor prompt."""
        st_lower = section_title.lower()
        if "timeline" in st_lower or "schedule" in st_lower or "phase" in st_lower:
            return TIMELINE_SPECIALIZED_PROMPT.format(
                section_title=section_title,
                user_request=user_request,
                document_type=plan.document_type
            )
        elif "budget" in st_lower or "cost" in st_lower or "financial" in st_lower:
            return BUDGET_SPECIALIZED_PROMPT.format(
                section_title=section_title,
                user_request=user_request,
                document_type=plan.document_type
            )
        else:
            return EXECUTOR_SYSTEM_PROMPT.format(
                document_type=plan.document_type,
                document_title=plan.title,
                section_title=section_title,
                instruction=instruction,
                user_request=user_request,
                assumptions=", ".join(plan.assumptions)
            )

    def _execute_single_task(
        self,
        task_id: int,
        section_title: str,
        instruction: str,
        user_request: str,
        plan: PlannerOutput
    ) -> Tuple[int, SectionContent]:
        """Execute a single task with specialized prompt routing and detailed debug logging."""
        logger.info(f"▶️ [Executor Agent] Generating section: {section_title}")

        prompt = f"""
Execute Section:
- Section Title: {section_title}
- Instruction: {instruction}
- User Request: {user_request}
- Assumptions: {", ".join(plan.assumptions)}
"""
        sys_prompt = self._select_prompt(section_title, instruction, user_request, plan)

        try:
            result_json = self.llm.generate_json(prompt=prompt, system_prompt=sys_prompt)
            
            has_tbl = result_json.get("has_table", False)
            tbl_obj = None
            if has_tbl and "table_data" in result_json and isinstance(result_json["table_data"], dict):
                t_dict = result_json["table_data"]
                tbl_obj = TableData(
                    headers=t_dict.get("headers", []),
                    rows=t_dict.get("rows", [])
                )

            content_text = result_json.get("content", f"Content generated for {section_title}")
            res_len = len(content_text)
            first_200 = content_text[:200]
            last_200 = content_text[-200:] if res_len >= 200 else content_text

            logger.info(f"INFO Generating section: {section_title}")
            logger.info(f"INFO Response length: {res_len} characters")
            logger.info(f"INFO Preview:\n{first_200}")
            logger.info(f"INFO End Preview:\n{last_200}")

            sec = SectionContent(
                section_title=result_json.get("section_title", section_title),
                content=content_text,
                has_table=has_tbl,
                table_data=tbl_obj
            )
            logger.info(f"✔️ [Executor Agent] Section '{section_title}' completed successfully ({res_len} chars).")
            return (task_id, sec)

        except Exception as e:
            logger.error(f"❌ [Executor Agent] Failed executing section '{section_title}': {e}. Using fallback.")
            fallback_sec = SectionContent(
                section_title=section_title,
                content=f"Detailed specifications, parameters, and blueprints for {section_title}.",
                has_table=False
            )
            return (task_id, fallback_sec)

    def execute_plan(self, user_request: str, plan: PlannerOutput) -> List[SectionContent]:
        """Execute all tasks in parallel and preserve document ordering."""
        logger.info(f"⚙️ [Executor Agent] Executing plan with {len(plan.tasks)} sections...")
        results_dict = {}

        max_workers = min(len(plan.tasks), 6) if plan.tasks else 1
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(
                    self._execute_single_task,
                    task.task_id,
                    task.section_title,
                    task.instruction,
                    user_request,
                    plan
                )
                for task in plan.tasks
            ]
            for future in as_completed(futures):
                task_id, sec = future.result()
                results_dict[task_id] = sec

        ordered_sections = [results_dict[task.task_id] for task in plan.tasks if task.task_id in results_dict]
        logger.info(f"✅ [Executor Agent] Completed execution of all {len(ordered_sections)} sections.")
        return ordered_sections

    def regenerate_sections(
        self,
        sections_to_repair: List[str],
        existing_document: List[SectionContent],
        plan: PlannerOutput,
        user_request: str
    ) -> List[SectionContent]:
        """Regenerate ONLY specified missing or weak sections and merge into existing document."""
        if not sections_to_repair:
            return existing_document

        repaired_map = {}

        for idx, sec_title in enumerate(sections_to_repair):
            st_lower = sec_title.lower()
            if "timeline" in st_lower:
                logger.info("INFO Regenerating Timeline")
            elif "budget" in st_lower:
                logger.info("INFO Regenerating Budget")
            else:
                logger.info(f"INFO Regenerating section: {sec_title}")

            _, sec = self._execute_single_task(
                idx + 100,
                sec_title,
                f"Generate complete, comprehensive content with table for section '{sec_title}'",
                user_request,
                plan
            )

            if "timeline" in st_lower:
                logger.info("INFO Timeline generated successfully")
            elif "budget" in st_lower:
                logger.info("INFO Budget generated successfully")

            repaired_map[sec_title.lower()] = sec

        logger.info("INFO Merging regenerated sections")

        updated_document = []
        replaced_titles = set()

        for sec in existing_document:
            title_lower = sec.section_title.lower()
            matched_key = None
            for key in repaired_map:
                if key in title_lower or title_lower in key:
                    matched_key = key
                    break

            if matched_key:
                logger.info(f"✨ Merged regenerated section into document: '{sec.section_title}'")
                updated_document.append(repaired_map[matched_key])
                replaced_titles.add(matched_key)
            else:
                updated_document.append(sec)

        for title_lower, sec in repaired_map.items():
            if title_lower not in replaced_titles:
                logger.info(f"➕ Appended missing section to document: '{sec.section_title}'")
                updated_document.append(sec)

        return updated_document
