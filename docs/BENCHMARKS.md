# Benchmark notes

Original experimental hardware: NVIDIA RTX 5060 8 GB, AMD Ryzen 7 5800X, 32 GB RAM, Windows. Backend: llama.cpp 1.2.0-dev, build 13418, commit b06819177. Q8 generator file: 350,674,176 bytes; F16 projector: 650,962,720 bytes.

The prior local experiments covered CLI CPU 4/8 threads, CUDA 8/16 layers, all GPU layers with CPU codec, full GPU, and persistent server GPU 8 layers/hybrid/full GPU. The original workspace contains generated WAVs, but contains no verified machine-readable full latency/VRAM report for these runs. Audio was excluded to protect the reference speaker.

Historical notes supplied during development reported about 2.87 s/phrase for the PyTorch CPU pipeline, 2.30 s for llama.cpp CPU, and 0.552 s for hybrid GPU generation plus CPU codec. These are **preliminary historical figures, not verified by this cleaned runner**; precise measurement scope, warmup, sample count and GPU memory must be checked before presenting them as reproducible results.

## Packaging validation (2026-12-20)

Four Python unit tests passed. A local CPU-8 smoke test loaded the model but the upstream binary could not open the WAV output in the restricted development workspace. Subsequent runs in a normal writable folder completed successfully using the GPU profiles below.

## Measured server results (2026-12-20, original corpus)

All seven profiles completed 14/14 requests; this is 98 successful requests. These runs used the original domain-specific French corpus, not the new repository corpus. They had low background GPU memory usage, but were not randomized or repeated trials. Each request used the same reference audio and transcript. No acoustic quality or pronunciation score was measured.

| GPU profile | Baseline MiB | Sampled increase MiB | Mean request s | Median request s | Audio seconds / wall second |
|---|---:|---:|---:|---:|---:|
| 2 layers | 584 | 555 | 2.803 | 2.760 | 1.139 |
| 4 layers | 566 | 926 | 2.688 | 2.580 | 1.181 |
| 6 layers | 631 | 1165 | 2.593 | 2.481 | 1.224 |
| 8 layers | 556 | 1410 | 2.586 | 2.375 | 1.218 |
| 16 layers | 587 | 2461 | 2.388 | 2.329 | 1.328 |
| Hybrid | 582 | 3519 | 2.009 | 1.919 | 1.572 |
| Full GPU | 650 | 4749 | 1.850 | 1.824 | 1.730 |

The 2-layer profile reduced the observed GPU-wide peak increase by 88.3% relative to full GPU in these runs; the average request took roughly 51.5% longer. The 4-layer profile stayed below 1 GiB of observed additional GPU memory and had slightly higher throughput. Neither result is a guaranteed absolute VRAM ceiling, nor a measurement of time to first audio.

### Additional workload stress test (not a controlled comparison)

With another GPU-intensive application running, hybrid CLI: 7,140 MiB baseline, +427 MiB sampled increase, mean 7.983 s, 14/14. Hybrid persistent server: 6,939 MiB baseline, +665 MiB sampled increase, mean 3.732 s, 14/14. The other application's memory and GPU load may have varied, so these results should not be used to attribute memory solely to the TTS process or infer a precise hardware limit.

## Measured server results (2026-12-20, neutral corpus)

The original domain-specific phrases have been replaced with neutral French phrases of comparable categories: tricky pronunciation, numbers and dates, short and long sentences, and different tones. The new corpus was used in a second seven-profile run, again with 98/98 completed requests.

| GPU profile | Baseline MiB | Sampled increase MiB | Mean request s | Median request s | Audio seconds / wall second |
|---|---:|---:|---:|---:|---:|
| 2 layers | 1305 | 580 | 2.842 | 2.775 | 1.123 |
| 4 layers | 1302 | 2577 | 2.985 | 2.771 | 1.074 |
| 6 layers | 3095 | 1171 | 3.350 | 3.197 | 0.949 |
| 8 layers | 3170 | 1419 | 2.923 | 2.829 | 1.110 |
| 16 layers | 3140 | 2407 | 2.611 | 2.572 | 1.247 |
| Hybrid | 3154 | 3502 | 2.167 | 2.118 | 1.482 |
| Full GPU | 3096 | 4609 | 2.114 | 2.055 | 1.518 |

**Limitation:** Background GPU memory increased from roughly 1.3 GiB to 3.1 GiB during this run. The GPU-wide sampled peak includes other GPU activity: the 4-layer result (2,577 MiB increase) is an outlier compared to the earlier 926 MiB measurement. These are exploratory observations, not a controlled comparison. In particular, do not claim that 4 layers intrinsically need 2,577 MiB. A repeat with stable background activity is required to make stronger comparative claims.

The 2-layer profile yielded 555 MiB and 580 MiB additional sampled memory at 1.139× and 1.123× speed respectively in the two different corpora, a promising repeat observation on one PC, not an absolute memory guarantee or a multi-device validation. These are aggregate real-time factors, not streaming time-to-first-audio guarantees.

See `neutral-performance.csv` and `neutral-performance.json` for the measured summary and per-request timing. No voice sample, transcript, output WAVs or backend logs are included.

## Replication

Run all cases with the same model, corpus, reference and hardware conditions. Save the JSON report and record backend version, driver, runtime, CPU/GPU, model hash and whether other GPU processes were running. Report failed phrases as well. Compare CLI with CLI and server with server. Use the same authorized reference in each case. Record quality separately; speed alone is not proof of intelligibility or cloning quality.

Do not publish generated WAVs or reference recordings without permission. Share numerical data instead.
