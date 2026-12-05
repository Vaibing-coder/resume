from pathlib import Path

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".rst", ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".xml",
    ".csv", ".sql", ".sh", ".bat", ".ps1", ".java", ".kt", ".go", ".rs", ".c",
    ".h", ".cpp", ".hpp", ".vue", ".svelte", ".env.example",
}


def normalize_query(query: str) -> str:
    return " ".join(query.split())


def split_into_chunks(text: str, chunk_lines: int = 40, overlap_lines: int = 8) -> list[dict]:
    if chunk_lines <= 0 or overlap_lines < 0 or overlap_lines >= chunk_lines:
        raise ValueError("overlap_lines must be non-negative and smaller than chunk_lines")
    lines = text.splitlines()
    if not lines:
        return []
    chunks = []
    step = chunk_lines - overlap_lines
    for start in range(0, len(lines), step):
        end = min(start + chunk_lines, len(lines))
        chunks.append({"index": len(chunks), "start_line": start + 1, "end_line": end, "text": "\n".join(lines[start:end])})
        if end == len(lines):
            break
    return chunks


def extension_for(filename: str) -> str:
    return Path(filename).suffix.lower()
