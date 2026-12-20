# Reverb-TTS Low VRAM Benchmark Toolkit

Reproduce CPU, CUDA and hybrid performance measurements for Reverb-TTS on Windows. The goal is to help developers choose a usable speech-generation setup when GPU memory is scarce, without claiming to be the original Reverb model or its llama.cpp implementation.

## Features

- Profile 2, 4, 6, 8 and 16 GPU layers, full GPU offloading, and hybrid CPU/GPU execution with CPU codec offloading.
- Benchmark cold CLI calls or a persistent local HTTP `/tts` server.
- Record end-to-end wall time, audio duration, real-time generation speed, and sampled NVIDIA GPU memory usage in JSON.
- Use a 14-phrase French test corpus; optionally provide another corpus and language.

## Installation (Windows)

1. Install Python 3.10+ and, for GPU tests, a working NVIDIA driver. There are no additional Python dependencies.
2. Obtain a compatible CPU/CUDA build of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases). The original experiments used **1.2.0-dev, build 13418, commit `b06819177`**. Ensure `llama-tts.exe` and `llama-server.exe` support Reverb-TTS; see the [upstream TTS documentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal/tts.md).
3. Download both Q8 model and F16 codec projection from [ggml-org/Reverb-TTS-GGUF](https://huggingface.co/ggml-org/Reverb-TTS-GGUF). The model weights are CC BY-NC 4.0, not included in this repository. Do not use the weights commercially without appropriate permission.
4. Arrange the dependencies:

```text
local/
  bin/                    # CPU executables and companion DLLs
  bin-cuda/               # CUDA executables and companion DLLs
  Reverb-TTS-Q8_0.gguf
  mmproj-Reverb-TTS-F16.gguf
private/
  reference.wav           # your own or explicitly authorized voice recording
  transcript.txt          # exact transcript, UTF-8
```
5. Run the local setup script from PowerShell:

```powershell
.\prepare-local.ps1 -Source "PATH_TO_YOUR_EXISTING_INSTALLATION"
```

If you already have the dependencies locally, `prepare-local.ps1` copies them into the ignored `local/` directory from your existing installation (no voice files are copied).


## Run

From the project directory in PowerShell:

```powershell
python benchmark.py --reference private/reference.wav --transcript private/transcript.txt --cases cpu-4 cpu-8 gpu-2 gpu-4 gpu-6 gpu-8 gpu-16 hybrid gpu-full
python benchmark.py --mode server --reference private/reference.wav --transcript private/transcript.txt --cases gpu-2 gpu-4 gpu-6 gpu-8 gpu-16 hybrid gpu-full
python -m unittest discover -s tests -v
```

For users with existing binaries in another location, pass `--runtime PATH`. Outputs are stored under `results/`, including generated audio, diagnostic logs and a JSON report. Logs may contain references or prompts; review them before sharing. All audio is ignored by Git by default; only publish examples with the speaker's informed permission.

## Interpreting results

The historical development PC has an RTX 5060 8 GB, Ryzen 7 5800X and 32 GB RAM. See [the benchmark notes](docs/BENCHMARKS.md) for what has and has not been reproduced. The CLI wall time includes process startup and loading; server request latency excludes server startup. GPU memory is sampled from the first GPU reported by `nvidia-smi`, not attributed to this process alone. Close unrelated GPU workloads for comparative runs, or explicitly document them.

## Preliminary measured performance

On the development PC, the persistent server with two GPU layers completed all 14 requests in each of two runs (one on the included neutral French corpus). It generated 1.12–1.14 seconds of audio per second of processing with a sampled global GPU memory increase of 555–580 MiB. All seven GPU profiles completed all 14 requests with the included corpus (98/98); latency and memory comparisons on that run are exploratory because background GPU usage changed between profiles. Memory differences are GPU-wide measurements, not guaranteed per-process budgets.

![Scatter plot showing speed versus sampled GPU memory increase for seven profiles](docs/preliminary-performance.svg)

The chart above depicts the earlier run with lower background GPU usage. See [measurements and protocol](docs/BENCHMARKS.md), [earlier numerical data](docs/preliminary-performance.csv), and the [neutral corpus summary](docs/neutral-performance.csv) and [per-request measurements](docs/neutral-performance.json).

## Attribution and licensing

- Reverb-TTS: [Software Mansion](https://huggingface.co/software-mansion/Reverb-TTS).
- Backend and GGUF conversion: [llama.cpp](https://github.com/ggml-org/llama.cpp) / [ggml-org](https://huggingface.co/ggml-org/Reverb-TTS-GGUF).
- This repository contains separate benchmark and setup code, not a new TTS model. The original benchmark and setup code in this repository is released under the MIT License. Third-party software, models and assets retain their respective licenses..

## Status

The portable runner has unit tests, and all seven GPU profiles completed all 14 requests on both the earlier and neutral corpora. A controlled repeat with stable background GPU usage, voice quality checks, CPU-only validation and independent replication remain to be done. Contributions and replication reports are welcome after the maintainer publishes the repository.
