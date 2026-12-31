// Share decoded audio, not a playhead. Each tap gets its own source.
export class QuackPlayer {
  constructor(url) {
    this.url = url;
    this.active = new Set();
  }

  prepare(context) {
    if (!context || this.loading) return this.loading;
    this.context = context;
    this.loading = fetch(this.url)
      .then((response) => response.arrayBuffer())
      .then((data) => context.decodeAudioData(data))
      .then((buffer) => {
        this.buffer = buffer;
        this.gain = context.createGain();
        this.gain.gain.value = 0.5;
        this.gain.connect(context.destination);
      })
      .catch(() => {
        this.loading = null;
      });
    return this.loading;
  }

  play() {
    if (this.active.size >= 12) this.stop(this.active.values().next().value);
    if (this.context?.state === "suspended") this.context.resume().catch(() => {});
    if (this.buffer) {
      const source = this.context.createBufferSource();
      source.buffer = this.buffer;
      source.connect(this.gain);
      source.onended = () => this.active.delete(source);
      this.active.add(source);
      source.start();
    } else {
      // Still decoding or Web Audio unavailable. Play now, without queuing old taps.
      const audio = new Audio(this.url);
      audio.volume = 0.5;
      audio.onended = () => this.active.delete(audio);
      this.active.add(audio);
      audio.play()?.catch(() => this.active.delete(audio));
    }
  }

  stop(source) {
    if (source.stop) source.stop();
    else source.pause();
    this.active.delete(source);
  }

  stopAll() {
    for (const source of this.active) this.stop(source);
  }
}
