import unittest
import tempfile
import wave
from pathlib import Path
from benchmark import parse_timings, summarize, wav_duration, CASES


class BenchmarkTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_timings('prompt eval 0.1s + generation 0.2s + vocoder 0.3s = total 0.6s')['engine_s'], 0.6)
        self.assertEqual(parse_timings('not a timing'), {})

    def test_summary(self):
        result = summarize([{'wall_s': 0.5, 'audio_s': 2}, {'error': 'failure'}, {'wall_s': 1.5, 'audio_s': 2}])
        self.assertEqual(result['success'], 2)
        self.assertEqual(result['attempted'], 3)
        self.assertEqual(result['median_wall_s'], 1.0)
        self.assertEqual(result['realtime_factor_speed'], 2.0)
        self.assertEqual(summarize([{'error': 'failure'}]), {'success': 0, 'attempted': 1})

    def test_wav(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.wav'
            with wave.open(str(path), 'wb') as f:
                f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(bytes(16000))
            self.assertEqual(wav_duration(path), 1.0)

    def test_cases(self):
        self.assertIn('--no-mmproj-offload', CASES['hybrid'][1])
        self.assertNotIn('--no-mmproj-offload', CASES['gpu-full'][1])
        self.assertEqual(CASES['cpu-4'][0], 4)
        for n in (2, 4, 6, 8, 16):
            self.assertEqual(CASES[f'gpu-{n}'][1], ['-ngl', str(n), '--no-mmproj-offload'])


if __name__ == '__main__':
    unittest.main()
