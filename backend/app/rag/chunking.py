import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.rag.config import settings

NAMESPACE = uuid.UUID('6f1c1a52-7c1e-4a58-9d3b-5f0e2a7b9c11')

ENTRY_PATTERN = re.compile(
    r'^QUESTION:\s*(.+?)\s*^ANSWER:\s*(.+?)(?=^QUESTION:|\Z)',
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)
QUESTION_MARKER = re.compile(r'^QUESTION:', re.MULTILINE | re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    source: str
    title: str
    text: str
    content_hash: str


def parse_file(path: Path) -> list[Chunk]:
    # utf-8-sig accepts files saved with or without a BOM (common on Windows).
    raw = path.read_text(encoding='utf-8-sig')
    chunks: list[Chunk] = []

    for question, answer in ENTRY_PATTERN.findall(raw):
        question = ' '.join(question.split())
        answer = '\n'.join(
            line.strip() for line in answer.strip().splitlines() if line.strip()
        )
        text = f'Question: {question}\nAnswer: {answer}'
        chunks.append(
            Chunk(
                chunk_id=str(uuid.uuid5(NAMESPACE, f'{path.name}:{question}')),
                source=path.name,
                title=question,
                text=text,
                content_hash=hashlib.sha256(text.encode('utf-8')).hexdigest(),
            )
        )

    declared = len(QUESTION_MARKER.findall(raw))
    if declared != len(chunks):
        raise ValueError(
            f'{path.name}: {declared} QUESTION entries found, '
            f'{len(chunks)} valid (missing ANSWER?)'
        )
    return chunks


def load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(settings.knowledge_dir.glob('*.txt')):
        chunks.extend(parse_file(path))

    ids = [c.chunk_id for c in chunks]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate questions found in the knowledge base.')
    return chunks