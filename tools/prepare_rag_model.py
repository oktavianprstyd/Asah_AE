"""Download the model revision expected by the AE embedding engine."""

from huggingface_hub import snapshot_download

from ai_service.embeddings import CACHE_DIR, E5_MODEL, E5_REVISION


def main():
    snapshot_download(E5_MODEL, revision=E5_REVISION, cache_dir=CACHE_DIR, token=False, allow_patterns=[
        "config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
        "special_tokens_map.json", "sentencepiece.bpe.model",
    ])
    print(f"Model siap: {E5_MODEL}@{E5_REVISION}")


if __name__ == "__main__":
    main()
