# Downloads

Every dataset, document, model and tool downloaded for this project. Python packages are listed in `uv.lock`.

| Date | What | Why | Source | Licence / terms | Stored in | Size / SHA-256 |
|---|---|---|---|---|---|---|
| 2026-12-30 | Labour law and Cabinet Resolution 1/2022, English PDF | Text to search and cite | mohre.gov.ae, address in `data/sources.json` | Official text; website terms apply, not redistributed, see `docs/DATA.md` | `data/raw/mohre-labour-law-en.pdf` | 1.1 MB / `db64033dcaefdd89` |
| 2026-12-30 | Labour law and Cabinet Resolution 1/2022, Arabic PDF | Text to search and cite | mohre.gov.ae, address in `data/sources.json` | Official text; website terms apply, not redistributed, see `docs/DATA.md` | `data/raw/mohre-labour-law-ar.pdf` | 0.6 MB / `b02030b1a0cbbe9a` |
| 2026-12-30 | Tokenizer file of `intfloat/multilingual-e5-small` (no model weights) | Check once that passages fit in 512 tokens | https://huggingface.co/intfloat/multilingual-e5-small | MIT (model page) | Temporary folder, not kept in the project | 17 MB |
| 2026-12-30 | `intfloat/multilingual-e5-small`, 8-bit ONNX weights, revision `614241f622f5` | Turns questions and passages into vectors | huggingface.co/intfloat/multilingual-e5-small, `onnx/model_qint8_avx512_vnni.onnx` | MIT (model page) | `models/multilingual-e5-small/` | 118 MB / `dd476dd0c2514e9b` |
| 2026-12-30 | Tokenizer of the same model and revision | Splits text the way the model expects | huggingface.co/intfloat/multilingual-e5-small, `onnx/tokenizer.json` | MIT (model page) | `models/multilingual-e5-small/` | 17 MB / `0b44a9d7b51c3c62` |
| 2026-12-30 | Full-size ONNX weights of the same model and revision | Check once that the 8-bit version gives nearly the same vectors | huggingface.co/intfloat/multilingual-e5-small, `onnx/model.onnx` | MIT (model page) | Temporary folder, deleted after the check | 470 MB / `ca456c06b3a9505d` |
| 2026-12-30 | `qwen3.5:4b` language model (already on this PC from project 03, not downloaded again) | Writes the answers | ollama.com/library/qwen3.5 | Apache 2.0 (licence text inside the model) | `C:/Users/<name>/.ollama/models` | 3.3 GB / `d8b0f5e9760c` |
| 2026-12-31 | `ziglang` 0.17.1 and `wasmtime` 51.0.0, Python packages for development | Compile the C++ word splitter to WebAssembly and test it | pypi.org, pinned in `uv.lock` | MIT; Apache 2.0 with LLVM exception | `.venv/` | see `uv.lock` |
