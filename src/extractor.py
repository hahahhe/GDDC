from pathlib import Path

from .llm import generate
from .models import ExtractionResponse

PROMPT_PATH = Path(__file__).resolve().parents[1] / 'prompts' / 'joint_extraction.txt'


def extract_triples(annotated_document, *, recorder, version_id, **kwargs):
    instruction = PROMPT_PATH.read_text(encoding='utf-8')
    prompt = f"{instruction}\n\n[문서]\n{annotated_document}"
    # Do not validate the whole list here: preserve valid items if one fails.
    return generate(prompt, ExtractionResponse, recorder=recorder,
                    version_id=version_id, **kwargs)
