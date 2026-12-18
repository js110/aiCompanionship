import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

function mic() {
  let Capture
  const frames = []
  runInNewContext(readFileSync(new URL('../src/lib/capture.js', import.meta.url), 'utf8'), {
    AudioWorkletProcessor: class {
      port = { postMessage: (buffer, transfer) => frames.push(structuredClone(buffer, { transfer })) }
    },
    registerProcessor: (name, Processor) => {
      assert.equal(name, 'mic-capture')
      Capture = Processor
    },
  })
  return { frames, capture: new Capture() }
}

test('one second of 48 kHz audio in 128-sample render quanta yields 50 complete 20 ms frames', () => {
  const { frames, capture } = mic()
  capture.process([[]])
  for (let i = 0; i < 375; i++) capture.process([[new Float32Array(128).fill(0.5)]])
  assert.equal(frames.length, 50)
  for (const frame of frames) {
    assert.equal(frame.byteLength, 640)
    const view = new DataView(frame)
    for (let n = 0; n < 320; n++) assert.equal(view.getInt16(n * 2, true), 16384)
  }
})

test('cross-quantum averaging, clipping and signed little endian samples', () => {
  const { frames, capture } = mic()
  capture.process([[Float32Array.of(2, 2)]])
  capture.process([[Float32Array.of(2, -2, -2, -2, 1, 0, -1)]])
  capture.process([[new Float32Array(951)]])
  assert.equal(frames.length, 1)
  assert.deepEqual([...new Uint8Array(frames[0], 0, 6)], [255, 127, 0, 128, 0, 0])
})
