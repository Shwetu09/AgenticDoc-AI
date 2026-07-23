"""Request schema definition."""

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    """Input payload schema for POST /agent."""

    request: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Natural language request for document creation.",
        examples=["Create a project proposal for an AI Hospital Management System."]
    )
