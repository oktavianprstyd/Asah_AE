"""Optional local multilingual E5 retrieval. Model files stay in an ignored cache."""

from functools import lru_cache
from pathlib import Path

import numpy as np


E5_MODEL = "intfloat/multilingual-e5-small"
E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
E5_VERSION = f"{E5_MODEL}@{E5_REVISION}:mean-pool-v1"
CACHE_DIR = Path(__file__).resolve().parents[1] / ".local_chroma" / "hf-cache" / "hub"


class EmbeddingUnavailable(RuntimeError):
    """Selected embedding model is unavailable on this host."""


@lru_cache(maxsize=1)
def _load_e5():
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
    except ImportError as error:
        raise EmbeddingUnavailable("Mode E5 membutuhkan ai_service/requirements-semantic.txt.") from error
    try:
        options = {"revision": E5_REVISION, "cache_dir": CACHE_DIR, "local_files_only": True}
        tokenizer = AutoTokenizer.from_pretrained(E5_MODEL, **options)
        torch.set_num_threads(min(torch.get_num_threads(), 4))
        model = AutoModel.from_pretrained(E5_MODEL, use_safetensors=True, **options).to("cpu").eval()
    except OSError as error:
        raise EmbeddingUnavailable("Model E5 belum tersimpan. Jalankan python -m tools.prepare_rag_model.") from error
    return tokenizer, model, torch


def encode_e5(texts: list[str], *, query: bool) -> np.ndarray:
    """Apply E5's role prefixes, masked mean pooling, and L2 normalization."""
    tokenizer, model, torch = _load_e5()
    prefix = "query: " if query else "passage: "
    batches = []
    with torch.inference_mode():
        for start in range(0, len(texts), 32):
            batch = tokenizer([prefix + text for text in texts[start:start + 32]],
                              max_length=512, padding=True, truncation=True, return_tensors="pt")
            hidden = model(**batch).last_hidden_state
            mask = batch["attention_mask"].unsqueeze(-1)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
            batches.append(torch.nn.functional.normalize(pooled, p=2, dim=1).numpy())
    return np.concatenate(batches).astype("float32", copy=False)
