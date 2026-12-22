# DevStation — Local AI Setup Guide (Windows 11)

DevStation prioritizes completely free local AI inference requiring zero API credits or subscriptions once weights are downloaded.

> **Offline Note:** Downloading model weights requires an initial internet connection once. Once downloaded locally, chat, project analysis, local retrieval, and core DevStation tools work offline (`offline_mode=True`).

---

## Option 1: Ollama (Primary Local Free Runtime)

1. Install Ollama for Windows from `https://ollama.com` and verify in Windows CMD:
   ```cmd
   ollama --version
   ```
2. Pull a hardware-appropriate quantized model (example for 4 GB VRAM + 16 GB RAM):
   ```cmd
   ollama pull qwen2.5-coder:1.5b
   ollama pull llama3.2:3b
   ```
3. Ensure Ollama is serving on `http://127.0.0.1:11434`.
4. Open **AI Assistant → Models & Hardware** (`/assistant/models`) to verify Ollama shows `reachable`, or add it under `/assistant/providers` (`Ollama (Local Free Engine)`).

---

## Option 2: LM Studio Local Server

1. Install LM Studio and download a GGUF quantized model (e.g., `Q4_K_M`).
2. Start LM Studio's **Local Server** tab on port `1234` (`http://127.0.0.1:1234/v1`).
3. Register provider type `lmstudio` in **AI Assistant → Providers** and click **Test & Discover Models**.

---

## Option 3: llama.cpp HTTP Server (`llama-server`)

1. Download or build `llama.cpp` Windows binaries containing `llama-server.exe`.
2. Start a local GGUF server with explicit context and GPU layer offload (`-ngl`):
   ```cmd
   llama-server.exe -m path\to\qwen2.5-coder-3b-q4_k_m.gguf --host 127.0.0.1 --port 8080 -ngl 20
   ```
3. Register provider type `llamacpp` (`http://127.0.0.1:8080/v1`) in **AI Assistant → Providers**.
