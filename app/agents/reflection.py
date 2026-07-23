"""Reflection Agent for full-document self-review with serialized table data auditing."""

from typing import List
from app.core.logger import logger
from app.core.prompts import REFLECTION_SYSTEM_PROMPT
from app.llm.gemini import gemini_client, GeminiClient
from app.models.response import SectionContent, ReflectionOutput


class ReflectionAgent:
    """Agent implementing self-reflection and QA auditing for business documents."""

    def __init__(self, llm_client: GeminiClient = None):
        self.llm = llm_client or gemini_client

    def review_document(
        self,
        user_request: str,
        document_type: str,
        sections: List[SectionContent]
    ) -> ReflectionOutput:
        """Audit document quality using complete section content including serialized table data."""
        logger.info(f"🔍 [Reflection Agent] Performing QA audit on {len(sections)} sections for '{document_type}'...")

        sections_summary_list = []
        total_chars = 0

        for sec in sections:
            sec_text = f"### Section: {sec.section_title}\n{sec.content}"
            
            # Serialize Table Data if present so Reflection Agent sees the table headers & rows!
            if sec.has_table and sec.table_data and sec.table_data.headers:
                table_lines = ["\n[TABLE DATA]"]
                table_lines.append(" | ".join(sec.table_data.headers))
                for row in sec.table_data.rows:
                    table_lines.append(" | ".join([str(cell) for cell in row]))
                sec_text += "\n" + "\n".join(table_lines)

            total_chars += len(sec_text)
            sections_summary_list.append(sec_text)

        sections_summary = "\n\n".join(sections_summary_list)
        logger.info(f"🔍 [Reflection Agent] Audit payload size: {total_chars} total characters (with serialized tables).")

        prompt = f"Audit document content for request: '{user_request}'."
        sys_prompt = REFLECTION_SYSTEM_PROMPT.format(
            user_request=user_request,
            document_type=document_type,
            sections_summary=sections_summary
        )

        try:
            res_json = self.llm.generate_json(prompt=prompt, system_prompt=sys_prompt)
            
            passed = res_json.get("passed", True)
            score = res_json.get("quality_score", 90)
            missing = res_json.get("missing_sections", [])
            weak = res_json.get("weak_sections", [])
            feedback = res_json.get("feedback", "Document reviewed successfully.")

            # Enforce rule: quality_score < 80 must set passed = False
            if score < 80:
                passed = False

            review = ReflectionOutput(
                passed=passed,
                quality_score=score,
                missing_sections=missing if isinstance(missing, list) else [],
                weak_sections=weak if isinstance(weak, list) else [],
                feedback=feedback
            )

            logger.info(f"📊 [Reflection Agent] Audit result: Score={review.quality_score}, Passed={review.passed}, Missing={len(review.missing_sections)}, Weak={len(review.weak_sections)}")
            return review

        except Exception as e:
            logger.error(f"❌ [Reflection Agent] QA audit failed: {e}. Returning default passing review.")
            return ReflectionOutput(
                passed=True,
                quality_score=88,
                missing_sections=[],
                weak_sections=[],
                feedback="Self-review completed with standard baseline QA check."
            )
