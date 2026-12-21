// Dual-rate external playback store (outside React state tree).
// - 60 Hz frame callbacks (`subscribeFrame`) drive Stage canvas + playhead needle ref directly.
// - ~15 Hz UI callbacks (`subscribeUi`) drive React timecode & transport buttons without 60fps App re-renders.
// - STRICT 0 Hz idle: zero requestAnimationFrame ticks when paused or stopped.

export type PlaybackSnapshot = {
  playing: boolean;
  tSec: number;
  fps: number;
};

const UI_THROTTLE_MS = 66; // ~15 Hz during active playback

class MotionPlaybackStore {
  private playing = false;
  private tSec = 0;
  private durationS = 15;
  private fps = 30;
  private loop = false;
  private rafId = 0;
  private lastTickMs = 0;
  private lastUiEmitMs = 0;
  private frameListeners = new Set<(tSec: number) => void>();
  private uiListeners = new Set<() => void>();
  private snapshot: PlaybackSnapshot = { playing: false, tSec: 0, fps: 30 };

  getState = (): PlaybackSnapshot => this.snapshot;

  configure(durationS: number, fps: number, loop: boolean): void {
    const nextDur = Number.isFinite(durationS) && durationS > 0 ? durationS : 15;
    const nextFps = Number.isFinite(fps) && fps > 0 ? fps : 30;
    const changedFps = nextFps !== this.fps;
    this.durationS = nextDur;
    this.fps = nextFps;
    this.loop = loop;
    const clamped = Math.max(0, Math.min(this.durationS, this.tSec));
    const changedT = clamped !== this.tSec;
    this.tSec = clamped;
    if (changedFps || changedT) {
      this.emitUiNow();
      if (changedT) this.emitFrame();
    }
  }

  play(): void {
    if (this.playing) return;
    if (!this.loop && this.tSec >= this.durationS - 1e-4) {
      this.tSec = 0;
    }
    this.playing = true;
    this.lastTickMs = typeof performance !== "undefined" ? performance.now() : Date.now();
    this.lastUiEmitMs = this.lastTickMs;
    this.emitUiNow();
    this.emitFrame();
    this.scheduleNextTick();
  }

  pause(): void {
    if (!this.playing && this.rafId === 0) return;
    this.playing = false;
    this.cancelTick();
    this.emitUiNow();
  }

  togglePlay(): void {
    if (this.playing) this.pause();
    else this.play();
  }

  stop(): void {
    this.playing = false;
    this.cancelTick();
    this.tSec = 0;
    this.emitUiNow();
    this.emitFrame();
  }

  seek(tSec: number): void {
    const clamped = Number.isFinite(tSec) ? Math.max(0, Math.min(this.durationS, tSec)) : 0;
    this.tSec = clamped;
    this.emitUiNow();
    this.emitFrame();
  }

  stepFrame(delta: number): void {
    if (this.playing) this.pause();
    const step = delta / Math.max(1, this.fps);
    let next = this.tSec + step;
    if (this.loop && this.durationS > 0) {
      next = ((next % this.durationS) + this.durationS) % this.durationS;
    } else {
      next = Math.max(0, Math.min(this.durationS, next));
    }
    this.tSec = next;
    this.emitUiNow();
    this.emitFrame();
  }

  subscribeFrame = (fn: (tSec: number) => void): (() => void) => {
    this.frameListeners.add(fn);
    return () => {
      this.frameListeners.delete(fn);
    };
  };

  subscribeUi = (fn: () => void): (() => void) => {
    this.uiListeners.add(fn);
    return () => {
      this.uiListeners.delete(fn);
    };
  };

  private scheduleNextTick(): void {
    if (!this.playing || this.rafId !== 0) return;
    if (typeof requestAnimationFrame !== "function") return;
    this.rafId = requestAnimationFrame(this.onTick);
  }

  private cancelTick(): void {
    if (this.rafId !== 0) {
      if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
  }

  private onTick = (now: number): void => {
    this.rafId = 0;
    if (!this.playing) return;
    const dt = Math.max(0, Math.min(0.05, (now - this.lastTickMs) / 1000));
    this.lastTickMs = now;

    let next = this.tSec + dt;
    let finished = false;
    if (this.durationS > 0) {
      if (this.loop) {
        next = ((next % this.durationS) + this.durationS) % this.durationS;
      } else if (next >= this.durationS) {
        next = this.durationS;
        finished = true;
      }
    }
    this.tSec = next;

    if (finished) {
      this.playing = false;
      this.emitFrame();
      this.emitUiNow();
      return; // Strict 0 Hz idle on natural end
    }

    this.emitFrame();
    if (now - this.lastUiEmitMs >= UI_THROTTLE_MS) {
      this.lastUiEmitMs = now;
      this.emitUiNow();
    }
    this.scheduleNextTick();
  };

  private emitFrame(): void {
    for (const fn of this.frameListeners) fn(this.tSec);
  }

  private emitUiNow(): void {
    this.snapshot = { playing: this.playing, tSec: this.tSec, fps: this.fps };
    for (const fn of this.uiListeners) fn();
  }
}

export const playbackStore = new MotionPlaybackStore();
