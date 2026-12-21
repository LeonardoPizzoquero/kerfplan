/// <reference lib="webworker" />
/** Runs the solver off the main thread: the local search may take up to a second. */

import { solve, type SolveMessage } from './solve';

self.onmessage = (event: MessageEvent<SolveMessage>) => {
  self.postMessage(solve(event.data));
};
