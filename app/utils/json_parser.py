"""JSON parsing and repair utility for LLM responses."""

import re
import json
import orjson
from typing import Any, Dict
from app.core.logger import logger


def clean_json_string(raw_str: str) -> str:
    """Strip markdown backticks and clean JSON string from LLM output."""
    cleaned = raw_str.strip()
    # Remove markdown block headers like ```json or ```
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE | re.MULTILINE)
    cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE)
    
    # Locate first '{' or '[' and last '}' or ']'
    match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(1)
        
    return cleaned.strip()


def parse_llm_json(raw_text: str) -> Dict[str, Any]:
    """Parse JSON string safely using orjson with fallback standard json."""
    cleaned_text = clean_json_string(raw_text)
    try:
        return orjson.loads(cleaned_text)
    except Exception as e:
        logger.warning(f"orjson parsing failed: {e}. Falling back to standard json parser.")
        try:
            return json.loads(cleaned_text)
        except Exception as json_err:
            logger.error(f"Failed to parse JSON string: {json_err}\nRaw Content:\n{raw_text}")
            raise ValueError(f"Invalid JSON returned by LLM: {json_err}")
