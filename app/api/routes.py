import os
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from app.core.logger import logger
from app.models.request import AgentRequest
from app.models.response import AgentResponse
from app.agents.coordinator import coordinator

router = APIRouter(tags=["Autonomous Agent"])


@router.post(
    "/agent",
    response_model=AgentResponse,
    status_code=status.HTTP_200_OK,
    summary="Process natural language request and produce executive document",
    description="Accepts a natural language request, generates a dynamic execution plan, executes tasks, performs quality reflection, and creates a formatted Word (.docx) document."
)
async def run_agent(payload: AgentRequest) -> AgentResponse:
    """Execute autonomous agent pipeline for input request."""
    logger.info(f"📥 [API] Received POST /agent request: '{payload.request}'")
    try:
        response = coordinator.process_request(payload.request)
        logger.info(f"📤 [API] Completed POST /agent request for: '{payload.request[:30]}...'")
        return response
    except Exception as e:
        logger.error(f"💥 [API] Error processing /agent request: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process autonomous agent request: {str(e)}"
        )


@router.get(
    "/download/{filename}",
    summary="Download generated docx file",
    description="Serve the generated docx document for download."
)
async def download_file(filename: str):
    """Download docx file by filename."""
    # Prevent path traversal security issues
    safe_filename = os.path.basename(filename)
    file_path = os.path.join("app", "generated_docs", safe_filename)
    
    if not os.path.exists(file_path):
        logger.warning(f"⚠️ [API] Download failed, file not found: {file_path}")
        raise HTTPException(status_code=404, detail="Requested document not found.")
    
    return FileResponse(
        path=file_path,
        filename=safe_filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

