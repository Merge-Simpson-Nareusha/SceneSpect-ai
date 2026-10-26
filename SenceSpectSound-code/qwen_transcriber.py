"""Qwen3-ASR 전사와 ForcedAligner 타임스탬프 생성."""

import gc
import time

from utils import format_timestamp, save_json

from config import (
    ALIGNER_MODEL_NAME,
    CPU_THREADS,
    OUT,
    QWEN_ATTENTION,
    QWEN_BATCH_SIZE,
    QWEN_CHUNK_SECONDS,
    QWEN_DEVICE,
    QWEN_DTYPE,
    QWEN_MAX_NEW_TOKENS,
    QWEN_MODEL_NAME,
    RUN,
    START,
)


def transcribe_qwen():
    """긴 문맥으로 Qwen 전사를 실행한 뒤 ForcedAligner로 시간을 붙입니다."""
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_asr import Qwen3ASRModel, Qwen3ForcedAligner
    from qwen_asr.inference.utils import split_audio_into_chunks

    torch.set_num_threads(CPU_THREADS)
    device = QWEN_DEVICE
    dtype = getattr(torch, QWEN_DTYPE)
    audio, sr = sf.read(RUN / "audio.wav", dtype="float32")
    # 문맥을 유지하는 긴 청크를 사용해 16GB Mac의 메모리 부담을 줄입니다.
    parts = split_audio_into_chunks(audio, sr, max_chunk_sec=QWEN_CHUNK_SECONDS)
    assert np.array_equal(np.concatenate([w for w, _ in parts])[: len(audio)], audio)
    t = time.perf_counter()
    model = Qwen3ASRModel.from_pretrained(
        QWEN_MODEL_NAME,
        dtype=dtype,
        device_map=device,
        attn_implementation=QWEN_ATTENTION,
        max_inference_batch_size=QWEN_BATCH_SIZE,
        max_new_tokens=QWEN_MAX_NEW_TOKENS,
    )
    model.model.generation_config.do_sample = False
    model.model.generation_config.temperature = None
    load = time.perf_counter() - t
    decoded = []
    chunk_texts = []
    original_asr = model._infer_asr

    def sync():
        if device == "mps":
            torch.mps.synchronize()

    def capture_asr(contexts, wavs, languages, infer=original_asr):
        value = infer(contexts, wavs, languages)
        decoded.extend(value)
        return value

    model._infer_asr = capture_asr
    print(
        "START B",
        device,
        str(dtype),
        "chunks",
        [len(w) / sr for w, _ in parts],
        flush=True,
    )
    sync()
    t = time.perf_counter()
    for i, (wav, offset) in enumerate(parts):
        result = model.transcribe(
            audio=(wav, sr), language="Korean", return_time_stamps=False
        )[0]
        chunk_texts.append(result.text)
        print("B ASR CHUNK", i + 1, offset, result.text, flush=True)
        save_json(
            OUT / "B_decoded_checkpoint.json",
            dict(decoded=decoded, chunk_texts=chunk_texts),
        )
    sync()
    asr_elapsed = time.perf_counter() - t
    # ASR 모델과 메서드 참조를 해제한 뒤 정렬 모델을 불러옵니다.
    del original_asr, capture_asr, model
    gc.collect()
    if device == "mps":
        torch.mps.empty_cache()
    t = time.perf_counter()
    aligner = Qwen3ForcedAligner.from_pretrained(
        ALIGNER_MODEL_NAME,
        dtype=dtype,
        device_map=device,
        attn_implementation=QWEN_ATTENTION,
    )
    load += time.perf_counter() - t
    words = []
    sync()
    t = time.perf_counter()
    for i, ((wav, offset), text) in enumerate(zip(parts, chunk_texts)):
        if text.strip():
            aligned = aligner.align(audio=(wav, sr), text=text, language="Korean")[0]
            words.extend(
                dict(
                    start=float(w.start_time) + offset,
                    end=float(w.end_time) + offset,
                    text=w.text,
                )
                for w in aligned
            )
        print("B ALIGNED CHUNK", i + 1, flush=True)
    sync()
    align_elapsed = time.perf_counter() - t
    elapsed = asr_elapsed + align_elapsed
    data = dict(
        model=QWEN_MODEL_NAME,
        aligner=ALIGNER_MODEL_NAME,
        device=device,
        dtype=str(dtype),
        attention=QWEN_ATTENTION,
        language="Korean",
        text="".join(chunk_texts),
        words=words,
        raw_decoded_chunks=decoded,
        chunk_texts=chunk_texts,
        chunk_durations=[len(w) / sr for w, _ in parts],
        chunk_offsets=[off for _, off in parts],
        max_new_tokens=QWEN_MAX_NEW_TOKENS,
        batch_size=QWEN_BATCH_SIZE,
        do_sample=False,
        transcribe_seconds=elapsed,
        load_download_seconds=load,
        asr_seconds=asr_elapsed,
        alignment_seconds=align_elapsed,
    )
    save_json(OUT / "B.json", data)
    print("B FULL TEXT", data["text"], flush=True)
    for w in words:
        print(
            f"B [{format_timestamp(START + w['start'])} --> {format_timestamp(START + w['end'])}] {w['text']}",
            flush=True,
        )
    print("B SECONDS", elapsed, "ASR", asr_elapsed, "ALIGN", align_elapsed, flush=True)
