"""Local AI Engine Detection, Hardware Profiling, Model Recommendations & Load/Unload."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import platform
import shutil
import subprocess
import threading
import time
from typing import AsyncIterator, Dict, List, Optional

import httpx
import psutil
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_session_factory
from src.ai.providers.base import AIProviderAdapterError, ProviderChatMessage, ProviderChatRequest
from src.ai.providers.llamacpp_adapter import LlamaCppAdapter
from src.ai.providers.ollama_adapter import OllamaAdapter
from src.ai.providers.registry import get_ai_adapter
from src.ai.schemas import (
    AIModelRecordSchema,
    HardwareProfileSchema,
    LocalEngineStatusSchema,
    ModelBenchmarkRequest,
    ModelRecommendationSchema,
    ModelTuneRequest,
)
from src.models.ai_assistant import AIModelRecord, AIProviderConfig, AISettings
from src.utils.secret_vault import resolve_secret


_GPU_CACHE_LOCK = threading.Lock()
_GPU_CACHE_DATA: Optional[Dict[str, object]] = None
_GPU_CACHE_TS: float = 0.0
_GPU_CACHE_TTL_SECONDS = 15.0


def _probe_nvidia_gpu() -> Dict[str, object]:
    """Safely inspect NVIDIA GPU VRAM, driver & utilization using nvidia-smi with a 15s TTL cache."""
    global _GPU_CACHE_DATA, _GPU_CACHE_TS
    now_mono = time.monotonic()
    with _GPU_CACHE_LOCK:
        if _GPU_CACHE_DATA is not None and (now_mono - _GPU_CACHE_TS) < _GPU_CACHE_TTL_SECONDS:
            return dict(_GPU_CACHE_DATA)

    exe = shutil.which("nvidia-smi")
    if not exe:
        result: Dict[str, object] = {"detected": False}
    else:
        try:
            proc = subprocess.run(
                [
                    exe,
                    "--query-gpu=name,memory.total,memory.free,driver_version,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                result = {"detected": False}
            else:
                parts = [p.strip() for p in proc.stdout.splitlines()[0].split(",")]
                if len(parts) < 4:
                    result = {"detected": False}
                else:
                    vram_total = int(float(parts[1])) if parts[1] else None
                    vram_free = int(float(parts[2])) if parts[2] else None
                    util = float(parts[4]) if len(parts) >= 5 and parts[4] else None
                    result = {
                        "detected": True,
                        "name": parts[0],
                        "vram_total_mb": vram_total,
                        "vram_free_mb": vram_free,
                        "driver": parts[3],
                        "util": util,
                    }
        except Exception:
            result = {"detected": False}

    with _GPU_CACHE_LOCK:
        _GPU_CACHE_DATA = dict(result)
        _GPU_CACHE_TS = time.monotonic()
    return dict(result)


def detect_hardware_profile() -> HardwareProfileSchema:
    """Detect real CPU, system RAM, disk space, and NVIDIA GPU VRAM/driver."""
    vm = psutil.virtual_memory()
    ram_total_mb = int(vm.total // (1024 * 1024))
    ram_available_mb = int(vm.available // (1024 * 1024))
    disk = psutil.disk_usage(str(settings.resolved_data_dir.drive or "C:\\"))
    disk_free_gb = round(disk.free / (1024 ** 3), 2)
    gpu = _probe_nvidia_gpu()

    warnings: List[str] = []
    if gpu.get("detected"):
        vram = gpu.get("vram_total_mb") or 0
        if vram <= 4608:
            warnings.append(
                f"{gpu.get('name')} has ~{round(vram / 1024, 1)} GB VRAM. Models >=7B cannot fit solely in VRAM and require partial GPU offload or CPU RAM fallback."
            )
    else:
        warnings.append("No NVIDIA CUDA GPU detected via nvidia-smi. Local models will run in CPU mode.")
    if ram_available_mb < 4096:
        warnings.append("Low available system RAM (<4 GB). Prefer compact 1.5B-3B Q4 quantized models to keep desktop responsive.")

    return HardwareProfileSchema(
        os_name=f"{platform.system()} {platform.release()}",
        cpu_cores_logical=psutil.cpu_count(logical=True) or 1,
        cpu_cores_physical=psutil.cpu_count(logical=False),
        ram_total_mb=ram_total_mb,
        ram_available_mb=ram_available_mb,
        disk_free_gb=disk_free_gb,
        gpu_detected=bool(gpu.get("detected")),
        gpu_name=gpu.get("name"),
        gpu_vram_total_mb=gpu.get("vram_total_mb"),
        gpu_vram_free_mb=gpu.get("vram_free_mb"),
        gpu_driver=gpu.get("driver"),
        gpu_utilization_percent=gpu.get("util"),
        warnings=warnings,
    )


def recommend_models_for_hardware(hw: Optional[HardwareProfileSchema] = None) -> List[ModelRecommendationSchema]:
    """Produce conservative local open-weights recommendations calibrated to detected RAM/VRAM."""
    profile = hw or detect_hardware_profile()
    ram_gb = profile.ram_total_mb / 1024.0
    vram_gb = (profile.gpu_vram_total_mb or 0) / 1024.0

    recs: List[ModelRecommendationSchema] = [
        ModelRecommendationSchema(
            model_id="qwen2.5-coder:1.5b",
            tier="Ultra-Fast Small Coding Model (Q4_K_M)",
            fit_mode="gpu_fit" if vram_gb >= 2.0 else "cpu_fallback",
            estimated_download_gb=1.1,
            recommended_ram_gb=4,
            recommended_vram_gb=2,
            notes="Reliable structured JSON action output & fast low-latency code help.",
            warning=None,
        ),
        ModelRecommendationSchema(
            model_id="llama3.2:3b",
            tier="Balanced General + Coding 3B (Q4_K_M)",
            fit_mode="gpu_fit" if vram_gb >= 3.5 else ("partial_gpu_hybrid" if vram_gb >= 2.0 else "cpu_fallback"),
            estimated_download_gb=2.0,
            recommended_ram_gb=6,
            recommended_vram_gb=3,
            notes="Good everyday reasoning, explanation, and general DevStation chat on 4 GB VRAM + 8–16 GB RAM.",
            warning=None if vram_gb >= 3.5 else "May spill some layers into system RAM if context window >4096.",
        ),
    ]

    if ram_gb >= 10.0:
        recs.append(
            ModelRecommendationSchema(
                model_id="qwen2.5-coder:7b",
                tier="Stronger Coding & Architecture 7B (Q4_K_M)",
                fit_mode="gpu_fit" if vram_gb >= 7.5 else ("partial_gpu_hybrid" if vram_gb >= 3.5 else "cpu_fallback"),
                estimated_download_gb=4.7,
                recommended_ram_gb=10,
                recommended_vram_gb=8,
                notes="Higher accuracy multi-step code review and FastAPI/React reasoning.",
                warning=(
                    "4 GB VRAM cannot hold a 7B model completely in VRAM; Ollama/llama.cpp will partially offload layers to system RAM (slower generation)."
                    if vram_gb < 7.5
                    else None
                ),
            )
        )
    return recs


def _find_engine_process_ram(match_substrings: tuple[str, ...]) -> Optional[float]:
    total_mb = 0.0
    found = False
    for proc in psutil.process_iter(["name", "memory_info"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if any(sub in name for sub in match_substrings):
                found = True
                mi = proc.info.get("memory_info")
                if mi:
                    total_mb += mi.rss / (1024 * 1024)
        except Exception:
            continue
    return round(total_mb, 1) if found else None


async def detect_local_engines() -> List[LocalEngineStatusSchema]:
    """Probe Ollama (11434), LM Studio (1234), and llama.cpp server (8080) without fake claims."""
    results: List[LocalEngineStatusSchema] = []

    # 1. Ollama
    ollama_cli = shutil.which("ollama")
    ollama_mem = _find_engine_process_ram(("ollama",))
    ollama_models: List[str] = []
    ollama_ok = False
    try:
        ollama_models = await OllamaAdapter().test_connection(base_url="http://127.0.0.1:11434", timeout_seconds=1.2)
        ollama_ok = True
    except Exception:
        pass
    results.append(
        LocalEngineStatusSchema(
            engine="ollama",
            label="Ollama Local Runtime",
            default_url="http://127.0.0.1:11434",
            cli_path=ollama_cli,
            running=bool(ollama_mem is not None or ollama_ok),
            reachable=ollama_ok,
            models=ollama_models,
            memory_mb=ollama_mem,
            notes="Install from ollama.com; downloads require internet once, then runs offline." if not ollama_cli else "CLI detected.",
        )
    )

    # 2. LM Studio
    lms_mem = _find_engine_process_ram(("lm studio", "lmstudio", "lms"))
    lms_models: List[str] = []
    lms_ok = False
    try:
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get("http://127.0.0.1:1234/v1/models")
            if r.status_code < 400:
                lms_ok = True
                lms_models = [str(m.get("id")) for m in (r.json().get("data") or []) if isinstance(m, dict) and m.get("id")]
    except Exception:
        pass
    results.append(
        LocalEngineStatusSchema(
            engine="lmstudio",
            label="LM Studio Local Server",
            default_url="http://127.0.0.1:1234/v1",
            cli_path=shutil.which("lms"),
            running=bool(lms_mem is not None or lms_ok),
            reachable=lms_ok,
            models=lms_models,
            memory_mb=lms_mem,
            notes="Enable Local Server inside LM Studio on port 1234.",
        )
    )

    # 3. llama.cpp server
    llama_cli = shutil.which("llama-server")
    llama_mem = _find_engine_process_ram(("llama-server", "llama.cpp"))
    llama_models: List[str] = []
    llama_ok = False
    try:
        llama_models = await LlamaCppAdapter().test_connection(base_url="http://127.0.0.1:8080/v1", timeout_seconds=1.2)
        llama_ok = True
    except Exception:
        pass
    results.append(
        LocalEngineStatusSchema(
            engine="llamacpp",
            label="llama.cpp HTTP Server",
            default_url="http://127.0.0.1:8080/v1",
            cli_path=llama_cli,
            running=bool(llama_mem is not None or llama_ok),
            reachable=llama_ok,
            models=llama_models,
            memory_mb=llama_mem,
            notes="Run `llama-server -m model.gguf --port 8080` for local GGUF serving.",
        )
    )

    return results


async def sync_provider_model_records(db: Session, provider: AIProviderConfig) -> List[AIModelRecordSchema]:
    """Persist truthful discovered model metadata into ai_models."""
    adapter_is_ollama = provider.provider_type == "ollama"
    detailed: List[dict] = []
    if adapter_is_ollama:
        try:
            detailed = await OllamaAdapter().list_model_details(base_url=provider.base_url, timeout_seconds=6.0)
        except Exception:
            detailed = []

    if not detailed:
        detailed = [{"model_id": mid} for mid in (provider.available_models or [])]

    existing = {
        row.model_id: row
        for row in db.execute(select(AIModelRecord).where(AIModelRecord.provider_id == provider.id)).scalars().all()
    }
    seen_ids = set()
    for item in detailed:
        mid = str(item.get("model_id") or "").strip()
        if not mid:
            continue
        seen_ids.add(mid)
        size_b = item.get("size_bytes")
        est_ram = int(round((size_b / (1024 * 1024)) * 1.25)) if size_b else None
        rec = existing.get(mid)
        if rec is None:
            rec = AIModelRecord(
                provider_id=provider.id,
                model_id=mid,
                display_name=mid,
                is_local=provider.is_local,
                is_free=bool(provider.is_local or provider.is_free_tier),
                size_bytes=size_b,
                quantization=item.get("quantization"),
                supports_streaming=True,
                estimated_ram_mb=est_ram,
                estimated_vram_mb=est_ram,
                is_loaded=bool(item.get("is_loaded", False)),
                metadata_json={k: v for k, v in item.items() if k != "model_id" and v is not None},
            )
            db.add(rec)
        else:
            rec.size_bytes = size_b
            rec.quantization = item.get("quantization") or rec.quantization
            rec.is_loaded = bool(item.get("is_loaded", False))
            rec.estimated_ram_mb = est_ram or rec.estimated_ram_mb
            rec.metadata_json = {k: v for k, v in item.items() if k != "model_id" and v is not None}

    for mid, row in list(existing.items()):
        if mid not in seen_ids:
            db.delete(row)

    db.commit()
    rows = db.execute(select(AIModelRecord).where(AIModelRecord.provider_id == provider.id)).scalars().all()
    return [AIModelRecordSchema.model_validate(r, from_attributes=True) for r in rows]


def list_model_records(db: Session) -> List[AIModelRecordSchema]:
    rows = db.execute(select(AIModelRecord).order_by(AIModelRecord.is_local.desc(), AIModelRecord.model_id.asc())).scalars().all()
    provs = {p.id: p.provider_type for p in db.execute(select(AIProviderConfig)).scalars().all()}
    out: List[AIModelRecordSchema] = []
    for r in rows:
        item = AIModelRecordSchema.model_validate(r, from_attributes=True)
        item.provider_type = provs.get(r.provider_id)
        out.append(item)
    return out


def validate_ollama_pull_target(db: Session, provider_id: int) -> tuple[str, Optional[str]]:
    settings_row = db.get(AISettings, 1)
    if settings_row and settings_row.offline_mode:
        raise HTTPException(
            status_code=403,
            detail="Offline mode is enabled; pulling models from the internet is disabled.",
        )
    provider = db.get(AIProviderConfig, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found.")
    if provider.provider_type != "ollama":
        raise HTTPException(status_code=400, detail="Explicit model pull is supported only for Ollama providers.")
    return provider.base_url, resolve_secret(db, provider.secret_ref)


async def stream_ollama_pull(
    provider_id: int,
    model_id: str,
    *,
    base_url: str,
    api_key: Optional[str] = None,
) -> AsyncIterator[str]:
    """Explicitly stream Ollama /api/pull download progress as SSE events."""
    SessionLocal = get_session_factory()

    yield f"data: {json.dumps({'type': 'start', 'model_id': model_id, 'status': 'starting'})}\n\n"
    try:
        async for evt in OllamaAdapter().pull_model_stream(
            base_url=base_url,
            model_id=model_id.strip(),
            api_key=api_key,
        ):
            frame = {
                "type": "progress",
                "model_id": model_id,
                "status": evt.get("status", "pulling"),
                "completed": evt.get("completed"),
                "total": evt.get("total"),
            }
            yield f"data: {json.dumps(frame)}\n\n"
    except AIProviderAdapterError as exc:
        yield f"data: {json.dumps({'type': 'error', 'message': exc.message})}\n\n"
        return

    with SessionLocal() as db:
        prov = db.get(AIProviderConfig, provider_id)
        if prov:
            try:
                details = await OllamaAdapter().list_model_details(base_url=prov.base_url, timeout_seconds=6.0)
                prov.available_models = [str(d.get("model_id")) for d in details if d.get("model_id")]
                db.commit()
                await sync_provider_model_records(db, prov)
            except Exception:
                pass
    yield f"data: {json.dumps({'type': 'done', 'model_id': model_id, 'status': 'success'})}\n\n"


async def delete_model_record(db: Session, model_record_id: int) -> dict:
    row = db.get(AIModelRecord, model_record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Model record not found.")
    provider = db.get(AIProviderConfig, row.provider_id)
    mid = row.model_id
    if provider and provider.provider_type == "ollama":
        await OllamaAdapter().delete_model(
            base_url=provider.base_url,
            model_id=mid,
            api_key=resolve_secret(db, provider.secret_ref),
        )
        provider.available_models = [m for m in list(provider.available_models or []) if m != mid]
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": model_record_id, "model_id": mid}


async def benchmark_model(db: Session, payload: ModelBenchmarkRequest) -> dict:
    provider = db.get(AIProviderConfig, payload.provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found.")
    adapter = get_ai_adapter(provider.provider_type)
    api_key = resolve_secret(db, provider.secret_ref)
    req = ProviderChatRequest(
        model=payload.model_id,
        messages=[ProviderChatMessage(role="user", content="Reply with numbers 1 to 15 separated by single spaces.")],
        temperature=0.0,
        max_tokens=96,
        timeout_seconds=45.0,
    )
    t0 = time.perf_counter()
    try:
        resp = await adapter.chat(req, base_url=provider.base_url, api_key=api_key)
    except AIProviderAdapterError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    elapsed_ms = max(1.0, (time.perf_counter() - t0) * 1000.0)
    out_tok = int(resp.output_tokens or max(1, len(resp.content) // 4))
    tok_per_sec = round(out_tok / (elapsed_ms / 1000.0), 2)
    summary = {
        "model_id": payload.model_id,
        "provider_id": provider.id,
        "latency_ms": round(elapsed_ms, 1),
        "output_tokens": out_tok,
        "tokens_per_sec": tok_per_sec,
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }
    rec = (
        db.execute(
            select(AIModelRecord).where(
                AIModelRecord.provider_id == provider.id,
                AIModelRecord.model_id == payload.model_id,
            )
        )
        .scalars()
        .first()
    )
    if rec:
        rec.last_benchmark_json = summary
        db.commit()
    return summary


def tune_model(db: Session, payload: ModelTuneRequest) -> AIModelRecordSchema:
    rec = (
        db.execute(
            select(AIModelRecord).where(
                AIModelRecord.provider_id == payload.provider_id,
                AIModelRecord.model_id == payload.model_id,
            )
        )
        .scalars()
        .first()
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Model record not found. Discover models first.")
    tuning = dict(rec.tuning_json or {})
    if payload.num_ctx is not None:
        tuning["num_ctx"] = payload.num_ctx
    if payload.num_gpu is not None:
        tuning["num_gpu"] = payload.num_gpu
    if payload.keep_alive is not None:
        tuning["keep_alive"] = payload.keep_alive
    rec.tuning_json = tuning
    db.commit()
    db.refresh(rec)
    prov = db.get(AIProviderConfig, rec.provider_id)
    dto = AIModelRecordSchema.model_validate(rec, from_attributes=True)
    dto.provider_type = prov.provider_type if prov else None
    return dto


async def toggle_ollama_model_memory(
    db: Session,
    *,
    provider_id: int,
    model_id: str,
    load: bool,
    num_gpu: Optional[int] = None,
) -> dict:
    provider = db.get(AIProviderConfig, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found.")
    if provider.provider_type != "ollama":
        raise HTTPException(status_code=400, detail="Explicit load/unload is supported only for Ollama providers.")
    res = await OllamaAdapter().set_model_loaded(
        base_url=provider.base_url,
        model_id=model_id,
        load=load,
        num_gpu=num_gpu,
    )
    row = (
        db.execute(
            select(AIModelRecord).where(
                AIModelRecord.provider_id == provider_id,
                AIModelRecord.model_id == model_id,
            )
        )
        .scalars()
        .first()
    )
    if row:
        row.is_loaded = load
        db.commit()
    return res
