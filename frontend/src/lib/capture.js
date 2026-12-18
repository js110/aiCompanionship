// The graph runs at 48 kHz. Keep the fractional frame across render quanta.
// Mono capture only. The node's output stays silent to avoid mic monitoring.
class MicCapture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.data = new DataView(new ArrayBuffer(640))
    this.offset = 0
    this.count = 0
    this.sum = 0
  }

  process(inputs) {
    const mono = inputs[0][0]
    if (!mono) return true
    for (const sample of mono) {
      this.sum += sample
      if (++this.count < 3) continue
      const value = Math.max(-1, Math.min(1, this.sum / 3))
      this.data.setInt16(this.offset, Math.round(value * (value < 0 ? 32768 : 32767)), true)
      this.offset += 2
      this.count = this.sum = 0
      if (this.offset === 640) {
        this.port.postMessage(this.data.buffer, [this.data.buffer])
        this.offset = 0
        this.data = new DataView(new ArrayBuffer(640))
      }
    }
    return true
  }
}

registerProcessor('mic-capture', MicCapture)
