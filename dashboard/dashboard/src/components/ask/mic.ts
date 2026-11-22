// Mic state machine for the Ask screen. Pure, no React; tested in mic.test.ts.

export type MicState = 'idle' | 'recording' | 'transcribing';
export type MicEvent = 'start' | 'stop' | 'done' | 'fail';

/** Pure state transition. Events that don't fit the current state are ignored. */
export function micNext(state: MicState, event: MicEvent): MicState {
  switch (state) {
    case 'idle':
      return event === 'start' ? 'recording' : 'idle';
    case 'recording':
      if (event === 'stop') return 'transcribing';
      if (event === 'fail') return 'idle';
      return 'recording';
    case 'transcribing':
      if (event === 'done') return 'idle';
      if (event === 'fail') return 'idle';
      return 'transcribing';
  }
}

/** Format milliseconds as m:ss for the recording clock. */
export function formatElapsed(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}
