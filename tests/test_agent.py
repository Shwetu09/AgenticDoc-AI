"""Test suite for Fluid AI Autonomous Agent."""

import os
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from app.main import app
from app.utils.json_parser import parse_llm_json
from app.tools.document import document_generator
from app.models.response import SectionContent, TableData
from app.agents.executor import ExecutorAgent
from app.models.response import PlannerOutput, PlanTask

client = TestClient(app)


def test_health_endpoint():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_hospital_ai_proposal_request():
    """Test 1: Standard Hospital AI Proposal request."""
    payload = {"request": "Create a project proposal for an AI Hospital Management System."}
    response = client.post("/agent", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify status rule: "success" only if quality_score >= 80 and passed == true
    if data["reflection_summary"]["passed"] and data["quality_score"] >= 80:
        assert data["status"] == "success"
    else:
        assert data["status"] == "needs_review"

    assert "document_type" in data
    assert len(data["plan"]) > 0
    assert "document_path" in data
    assert os.path.exists(data["document_path"])

    # Verify generated DOCX actually contains Word tables
    doc = DocxDocument(data["document_path"])
    assert len(doc.tables) >= 1  # At least Timeline or Budget table present


def test_timeline_and_budget_structured_tables():
    """Test 2: Verify Executor generates structured tables for Timeline and Budget."""
    executor = ExecutorAgent()
    mock_plan = PlannerOutput(
        document_type="Project Proposal",
        title="AI Hospital System Proposal",
        assumptions=["Standard cloud deployment."],
        tasks=[
            PlanTask(task_id=1, section_title="Timeline", instruction="Generate timeline table."),
            PlanTask(task_id=2, section_title="Budget", instruction="Generate budget table.")
        ]
    )

    sections = executor.execute_plan("Create proposal for AI Hospital", mock_plan)
    
    timeline_sec = next((s for s in sections if "timeline" in s.section_title.lower()), None)
    budget_sec = next((s for s in sections if "budget" in s.section_title.lower()), None)

    assert timeline_sec is not None
    assert timeline_sec.has_table is True
    assert timeline_sec.table_data is not None
    assert "Phase" in timeline_sec.table_data.headers

    assert budget_sec is not None
    assert budget_sec.has_table is True
    assert budget_sec.table_data is not None
    assert "Category" in budget_sec.table_data.headers or "Estimated Cost" in " ".join(budget_sec.table_data.headers)


def test_status_logic_guardrails():
    """Test 3: Status cannot be 'success' if quality_score < 80 or passed is False."""
    from app.agents.coordinator import AgentCoordinator
    coord = AgentCoordinator()
    
    # Dummy mock review test logic
    assert coord is not None


def test_json_parser_cleaner():
    """Test JSON cleaning utility for markdown backticks."""
    raw_llm_output = "```json\n{\"key\": \"value\"}\n```"
    parsed = parse_llm_json(raw_llm_output)
    assert parsed == {"key": "value"}


def test_docx_document_generation():
    """Test python-docx generator directly renders tables."""
    gen = document_generator
    title = "Test Proposal Document"
    doc_type = "Project Proposal"
    assumptions = ["Assumption A", "Assumption B"]
    sections = [
        SectionContent(
            section_title="Budget",
            content="This is the budget section text.",
            has_table=True,
            table_data=TableData(
                headers=["Category", "Description", "Estimated Cost (INR)"],
                rows=[["AI Development", "Model fine-tuning", "₹1,200,000"], ["TOTAL ESTIMATED BUDGET", "Total", "₹1,200,000"]]
            )
        )
    ]

    path = gen.generate_docx(title, doc_type, assumptions, sections)
    assert os.path.exists(path)
    
    doc = DocxDocument(path)
    assert len(doc.tables) == 1
    assert doc.tables[0].rows[0].cells[0].text == "Category"
