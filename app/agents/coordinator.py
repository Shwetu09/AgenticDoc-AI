"""Agent Coordinator orchestrating Planner, Executor, Reflection loop, and Document Generator."""

from app.core.logger import logger
from app.agents.planner import PlannerAgent
from app.agents.executor import ExecutorAgent
from app.agents.reflection import ReflectionAgent
from app.tools.document import DocumentGenerator
from app.models.response import AgentResponse


class AgentCoordinator:
    """Orchestrates end-to-end autonomous agent workflow with self-healing reflection loops."""

    def __init__(self):
        self.planner = PlannerAgent()
        self.executor = ExecutorAgent()
        self.reflection = ReflectionAgent()
        self.doc_generator = DocumentGenerator()

    def process_request(self, user_request: str) -> AgentResponse:
        """Run full autonomous pipeline with self-correction retry loop."""
        logger.info(f"🏁 [Coordinator] Starting request processing: '{user_request}'")

        # Step 1: Planner Agent
        plan = self.planner.create_plan(user_request)
        logger.info(f"INFO Planner completed: '{plan.document_type}' with {len(plan.tasks)} tasks.")

        # Step 2: Executor Agent (Initial Generation)
        document_sections = self.executor.execute_plan(user_request, plan)
        logger.info("INFO Executor completed initial section generation.")

        # Step 3: Reflection Agent Initial Audit
        review = self.reflection.review_document(
            user_request=user_request,
            document_type=plan.document_type,
            sections=document_sections
        )
        logger.info(f"INFO Reflection score = {review.quality_score}")

        attempt = 0
        max_attempts = 2

        # Autonomous Self-Healing Retry Loop
        while (not review.passed or review.quality_score < 80) and attempt < max_attempts:
            sections_to_repair = list(set(review.missing_sections + review.weak_sections))
            
            if not sections_to_repair:
                logger.info("⚠️ Quality score < 80 but no explicit sections flagged. Targeting Timeline and Budget.")
                sections_to_repair = ["Timeline", "Budget"]

            logger.info("INFO Regenerating missing sections:\n" + "\n".join(sections_to_repair))

            # Step 4: Regenerate ONLY missing/weak sections using specialized prompts
            document_sections = self.executor.regenerate_sections(
                sections_to_repair=sections_to_repair,
                existing_document=document_sections,
                plan=plan,
                user_request=user_request
            )

            # Re-evaluate with Reflection Agent
            logger.info("INFO Running Reflection again")
            review = self.reflection.review_document(
                user_request=user_request,
                document_type=plan.document_type,
                sections=document_sections
            )
            
            attempt += 1
            logger.info(f"INFO Reflection score = {review.quality_score}")

        logger.info(f"✅ Final document quality score = {review.quality_score} (Completed after {attempt} repair attempt(s)).")

        # Determine API Response Status
        # Requirement: status = "success" ONLY when reflection.passed == True AND quality_score >= 80
        if review.passed and review.quality_score >= 80:
            final_status = "success"
        else:
            final_status = "needs_review"
            logger.warning(f"⚠️ Setting status='needs_review' because passed={review.passed}, quality_score={review.quality_score}")

        # Step 5: Document Generator
        docx_filepath = self.doc_generator.generate_docx(
            title=plan.title,
            document_type=plan.document_type,
            assumptions=plan.assumptions,
            sections=document_sections
        )
        logger.info("INFO Final document generated")

        task_titles = [f"Task #{t.task_id}: {t.section_title}" for t in plan.tasks]

        return AgentResponse(
            status=final_status,
            document_type=plan.document_type,
            quality_score=review.quality_score,
            repair_attempts=attempt,
            plan=task_titles,
            assumptions=plan.assumptions,
            document_path=docx_filepath,
            reflection_summary={
                "passed": review.passed,
                "quality_score": review.quality_score,
                "missing_sections": review.missing_sections,
                "weak_sections": review.weak_sections,
                "feedback": review.feedback
            }
        )


coordinator = AgentCoordinator()
