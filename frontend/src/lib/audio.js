/** Plays WAV clips one after another. */
export class AudioQueue {
  constructor(onChange) {
    this.onChange = onChange
    this.queue = []
    this.current = null
  }

  push(blob) {
    this.queue.push(blob)
    if (!this.current) this.next()
  }

  next() {
    const blob = this.queue.shift()
    if (!blob) {
      this.current = null
      this.onChange(false)
      return
    }
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    this.current = audio
    this.onChange(true)
    const finish = () => {
      URL.revokeObjectURL(url)
      if (this.current === audio) this.next()
    }
    audio.onended = finish
    audio.onerror = finish
    audio.play().catch(finish)
  }

  clear() {
    this.queue = []
    if (!this.current) return
    const audio = this.current
    this.current = null
    audio.pause()
    URL.revokeObjectURL(audio.src)
    this.onChange(false)
  }
}

const SILENCE_MS = 1600
const NO_SPEECH_MS = 10000
const MAX_MS = 120000
const SPEECH_LEVEL = 0.02

/**
 * Records the microphone until stop() is called or the speaker goes quiet.
 * onDone receives the recording, or null when nothing was said.
 */
export async function startRecording({ onLevel, onDone }) {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('Voice needs a modern browser on localhost or HTTPS.')
  }
  let stream
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true },
    })
  } catch (e) {
    throw new Error(
      e.name === 'NotFoundError'
        ? 'No microphone was found.'
        : 'Microphone access is blocked. Allow it in your browser settings.',
    )
  }

  const context = new AudioContext()
  const analyser = context.createAnalyser()
  analyser.fftSize = 1024
  context.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)

  const recorder = new MediaRecorder(stream)
  const chunks = []
  const started = Date.now()
  let lastSpeech = 0
  let keep = true

  const stop = (keepAudio = true) => {
    if (recorder.state === 'inactive') return
    keep = keepAudio
    recorder.stop()
  }

  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    const level = Math.sqrt(samples.reduce((sum, s) => sum + s * s, 0) / samples.length)
    const now = Date.now()
    onLevel(level)
    if (level > SPEECH_LEVEL) lastSpeech = now
    if (lastSpeech ? now - lastSpeech > SILENCE_MS : now - started > NO_SPEECH_MS) stop(Boolean(lastSpeech))
    else if (now - started > MAX_MS) stop()
  }, 80)

  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data)
  recorder.onstop = () => {
    clearInterval(timer)
    stream.getTracks().forEach((t) => t.stop())
    context.close()
    onLevel(0)
    onDone(keep && chunks.length ? new Blob(chunks, { type: recorder.mimeType }) : null)
  }
  recorder.start()
  return { stop }
}
