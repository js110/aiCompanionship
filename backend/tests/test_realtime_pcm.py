import asyncio
import io
import struct
import wave
import unittest

from services.cloud_voice_service import wav_pcm_frames


def fixture():
    buf = io.BytesIO()
    pcm = struct.pack("<h", 1000) * 3000
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "none"))
        wav.writeframes(pcm)
    return buf.getvalue(), pcm


class RealtimePCMTests(unittest.IsolatedAsyncioTestCase):
    async def test_first_pcm_before_upstream_finishes(self):
        wav, pcm = fixture()
        release = asyncio.Event()

        async def upstream():
            yield wav[:7]
            yield wav[7:1001]   # partial sample
            await release.wait()
            yield wav[1001:]

        generator = wav_pcm_frames(upstream())
        rate, first = await asyncio.wait_for(anext(generator), 0.5)
        self.assertEqual(rate, 24000)
        self.assertTrue(first)
        self.assertEqual(len(first) % 2, 0)
        release.set()
        rest = b"".join([part async for _, part in generator])
        self.assertEqual(first + rest, pcm)

    async def test_reject_truncated_and_non_wav(self):
        wav, _ = fixture()
        for invalid in (b"not a wav response", wav[:-1]):
            async def upstream():
                yield invalid
            with self.assertRaises(ValueError):
                _ = [chunk async for chunk in wav_pcm_frames(upstream())]

    async def test_extra_chunks_and_unknown_length(self):
        wav, pcm = fixture()
        # Streams can declare an unknown data length. An odd-sized JUNK
        # chunk before fmt is padded to an even boundary.
        data = wav[:12] + b"JUNK" + struct.pack("<I", 3) + b"abc\0" + wav[12:]
        idx = data.index(b"data") + 4
        for sentinel in (0xffffffff, 0x7fff0000):
            stream = data[:idx] + struct.pack("<I", sentinel) + data[idx+4:]
            async def upstream():
                for start in range(0, len(stream), 19):
                    yield stream[start:start+19]
            self.assertEqual(b"".join([p async for _, p in wav_pcm_frames(upstream())]), pcm)
