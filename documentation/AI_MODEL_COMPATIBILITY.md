# DevStation — Hardware Detection & Model Compatibility Guide

DevStation inspects real host hardware via `agent/src/ai/local_engine_manager.py` (`psutil` + `nvidia-smi` when available) rather than guessing system specs.

## Observed System Example (Reference Windows 11 Host)

- **GPU:** NVIDIA GeForce RTX 2050 (`4096 MiB` total VRAM)
- **Implication:** 4 GB VRAM cannot fit full 7B+ Q4 models solely inside GPU memory alongside OS display buffers.

## Conservative Model Sizing Matrix

| Quantized Model Size (Q4_K_M) | Approximate Download | Minimum Recommended RAM | VRAM Fit Guidance | Behavior on 4 GB VRAM GPU |
|---|---|---|---|---|
| **1.5B** (e.g. `qwen2.5-coder:1.5b`) | ~1.1 GB | 4 GB+ | Fits easily in 2–4 GB VRAM | `gpu_fit` (fast inference) |
| **3B** (e.g. `llama3.2:3b`) | ~2.0 GB | 6 GB+ | Fits in 4 GB VRAM at modest context (`<=4096`) | `gpu_fit` / `partial_gpu_hybrid` at high context |
| **7B–8B** (e.g. `qwen2.5-coder:7b`) | ~4.7 GB | 10 GB+ | Needs ~6–8 GB VRAM for full offload | `partial_gpu_hybrid` (spills layers into system RAM; slower) |

## Small-Model Structured Action Compatibility

Small local models (`1.5B–3B`) do not rely solely on native OpenAI function-calling APIs. DevStation's Orchestrator uses:
- Compact JSON action prompts (`{"steps": [{"title": ..., "tool_id": ..., "arguments": ...}]}`)
- Backend schema & tool-catalog validation rejecting hallucinated tool names
- Deterministic rule-based task planning fallback when small models omit valid JSON
- Explicit Ollama load/unload controls (`/api/v1/ai/models/memory-state`) so developers avoid running multiple large models at once.
