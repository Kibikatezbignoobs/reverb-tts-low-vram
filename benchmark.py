"""Portable Reverb-TTS llama.cpp benchmark; Python standard library only."""
from __future__ import annotations

import argparse
import base64
import json
import re
import socket
import statistics
import subprocess
import threading
import time
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {
    "gpu-2": (8, ["-ngl", "2", "--no-mmproj-offload"], True),
    "gpu-4": (8, ["-ngl", "4", "--no-mmproj-offload"], True),
    "gpu-6": (8, ["-ngl", "6", "--no-mmproj-offload"], True),
    'cpu-4': (4, ['-ngl', '0'], False),
    'cpu-8': (8, ['-ngl', '0'], False),
    'gpu-8': (8, ['-ngl', '8', '--no-mmproj-offload'], True),
    'gpu-16': (8, ['-ngl', '16', '--no-mmproj-offload'], True),
    'hybrid': (8, ['-ngl', '99', '--no-mmproj-offload'], True),
    'gpu-full': (8, ['-ngl', '99'], True),
}
TIMINGS = re.compile(r'prompt eval ([\d.]+)s\s*\+ generation ([\d.]+)s\s*\+ vocoder ([\d.]+)s\s*= total ([\d.]+)s')


def parse_timings(log):
    match = TIMINGS.search(log)
    return dict(zip(('prompt_s', 'generation_s', 'vocoder_s', 'engine_s'), map(float, match.groups()))) if match else {}


def wav_duration(path):
    with wave.open(str(path), 'rb') as f:
        return f.getnframes() / f.getframerate()


def gpu_memory():
    try:
        out = subprocess.check_output(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], text=True, timeout=4)
        return int(out.splitlines()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


class Monitor:
    def __init__(self):
        self.baseline = gpu_memory()
        self.peak = self.baseline
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.sample, daemon=True)

    def sample(self):
        while not self.stop.is_set():
            value = gpu_memory()
            if value is not None:
                self.peak = max(value, self.peak or value)
            self.stop.wait(0.2)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=5)

    def delta(self):
        return self.peak - self.baseline if self.peak is not None and self.baseline is not None else None


def summarize(rows):
    good = [r for r in rows if 'wall_s' in r and 'error' not in r]
    if not good:
        return {'success': 0, 'attempted': len(rows)}
    return {'success': len(good), 'attempted': len(rows),
            'median_wall_s': statistics.median(r['wall_s'] for r in good),
            'mean_wall_s': statistics.mean(r['wall_s'] for r in good),
            'realtime_factor_speed': sum(r['audio_s'] for r in good) / sum(r['wall_s'] for r in good)}


def run_cli(args, exe, common, phrases, folder, transcript):
    rows = []
    for key, text in phrases:
        target = folder / f'{key}.wav'
        try:
            start = time.perf_counter()
            command = [str(exe), *common, '--tts-lang', args.lang, '--tts-speaker-file', str(args.reference),
                       '--tts-speaker-text', transcript, '-p', text, '--output', target.name]
            result = subprocess.run(command, cwd=folder, capture_output=True, encoding='utf-8', errors='replace', timeout=args.timeout)
            elapsed = time.perf_counter() - start
            (folder / f'{key}.log').write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
            if result.returncode or not target.exists():
                raise RuntimeError(f'llama-tts exited with code {result.returncode} or returned no WAV; see {key}.log locally')
            rows.append({'id': key, 'wall_s': elapsed, 'audio_s': wav_duration(target),
                         **parse_timings(result.stdout + result.stderr)})
        except (OSError, ValueError, RuntimeError, EOFError, wave.Error, subprocess.TimeoutExpired) as e:
            rows.append({'id': key, 'error': str(e)})
        print(rows[-1], flush=True)
    return rows


def run_server(args, exe, common, phrases, folder, transcript):
    rows = []
    endpoint = f'http://127.0.0.1:{args.port}'
    # Do not silently use a server already running on this port.
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(('127.0.0.1', args.port)) == 0:
            raise RuntimeError('A server already responds on this port; choose --port.')
    with (folder / 'server.log').open('wb') as log:
        process = subprocess.Popen([str(exe), *common, '--host', '127.0.0.1', '--port', str(args.port)],
                                   stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError('llama-server exited before becoming ready')
            try:
                with urllib.request.urlopen(endpoint + '/health', timeout=2):
                    break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError('llama-server startup timeout')
        reference = base64.b64encode(args.reference.read_bytes()).decode('ascii')
        for key, text in phrases:
            try:
                body = json.dumps({'input': text, 'lang': args.lang, 'speaker_ref_b64': reference,
                                   'speaker_ref_text': transcript}).encode()
                request = urllib.request.Request(endpoint + '/tts', data=body, headers={'Content-Type': 'application/json'})
                start = time.perf_counter()
                with urllib.request.urlopen(request, timeout=args.timeout) as response:
                    data = response.read()
                elapsed = time.perf_counter() - start
                target = folder / f'{key}.wav'
                target.write_bytes(data)
                rows.append({'id': key, 'wall_s': elapsed, 'audio_s': wav_duration(target)})
            except (OSError, ValueError, EOFError, wave.Error) as e:
                rows.append({'id': key, 'error': str(e)})
            print(rows[-1], flush=True)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['cli', 'server'], default='cli')
    parser.add_argument('--cases', nargs='+', choices=CASES, default=['hybrid'])
    parser.add_argument('--runtime', type=Path, default=ROOT / 'local')
    parser.add_argument('--reference', type=Path, required=True, help='Your own authorized reference WAV')
    parser.add_argument('--transcript', type=Path, required=True, help='UTF-8 text file containing its exact transcript')
    parser.add_argument('--corpus', type=Path, default=ROOT / 'corpus.json')
    parser.add_argument('--lang', default='fr', choices=['fr','en','de','es','it','pl','pt'])
    parser.add_argument('--output', type=Path, default=ROOT / 'results')
    parser.add_argument('--port', type=int, default=9931)
    parser.add_argument('--timeout', type=int, default=120)
    args = parser.parse_args()
    args.reference = args.reference.resolve()
    runtime = args.runtime.resolve()
    model = runtime / 'Reverb-TTS-Q8_0.gguf'
    projector = runtime / 'mmproj-Reverb-TTS-F16.gguf'
    for path in (args.reference, args.transcript, model, projector, args.corpus):
        if not path.is_file():
            parser.error(f'Missing file: {path}')
    transcript = args.transcript.read_text(encoding='utf-8-sig').strip()
    if not transcript:
        parser.error('Reference transcript is empty')
    phrases = json.loads(args.corpus.read_text(encoding='utf-8-sig'))
    if not phrases or any(not re.fullmatch(r'[A-Za-z0-9_-]+', k) or not t for k, t in phrases):
        parser.error('Corpus must contain safe unique IDs and nonempty text')
    if len({k for k, _ in phrases}) != len(phrases):
        parser.error('Duplicate corpus IDs')
    output = args.output.resolve() / f'{args.mode}-{time.strftime("%Y%m%d-%H%M%S")}-{time.time_ns()}'
    output.mkdir(parents=True)
    reports = []
    for name in args.cases:
        threads, flags, cuda = CASES[name]
        exe = runtime / ('bin-cuda' if cuda else 'bin') / ('llama-tts.exe' if args.mode == 'cli' else 'llama-server.exe')
        if not exe.is_file():
            parser.error(f'Missing executable: {exe}')
        common = ['-m', str(model), '--mmproj', str(projector), '-t', str(threads), *flags]
        folder = output / name
        folder.mkdir(exist_ok=True)
        print(f'\n{name}: {flags}', flush=True)
        with Monitor() as monitor:
            rows = (run_cli if args.mode == 'cli' else run_server)(args, exe, common, phrases, folder, transcript)
        report = {'case': name, 'threads': threads, 'flags': flags, 'gpu0_baseline_mib': monitor.baseline,
                  'gpu0_sampled_peak_delta_mib': monitor.delta(), **summarize(rows), 'rows': rows}
        reports.append(report)
        (output / 'report.json').write_text(json.dumps(reports, indent=2), encoding='utf-8')
        print({k: v for k, v in report.items() if k != 'rows'}, flush=True)
    return 0 if all(r['success'] == r['attempted'] for r in reports) else 1


if __name__ == '__main__':
    raise SystemExit(main())
