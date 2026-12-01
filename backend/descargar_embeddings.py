# ============================================================
# INMOAGENT AI
# DESCARGA DEL MODELO DE EMBEDDINGS PARA RAILWAY
# ============================================================

import os

from pathlib import Path
from huggingface_hub import snapshot_download


MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"

DESTINO = Path(
    os.getenv(
        "EMBEDDING_PATH",
        "/app/embedding_model"
    )
)

DESTINO.mkdir(parents=True, exist_ok=True)

print("Descargando modelo de embeddings...", flush=True)

snapshot_download(
    repo_id=MODELO,
    revision=REVISION,
    local_dir=str(DESTINO),
    allow_patterns=[
        "config.json",
        "config_sentence_transformers.json",
        "modules.json",
        "sentence_bert_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "sentencepiece.bpe.model",
        "model.safetensors",
        "1_Pooling/*"
    ]
)

if not (DESTINO / "model.safetensors").is_file():
    raise RuntimeError("No se descargaron los pesos del modelo.")

print("Modelo descargado correctamente.", flush=True)
print("Ubicacion:", DESTINO, flush=True)