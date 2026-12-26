import type { BallEvent } from './ball';

export interface LiveBallMessage {
  type: 'ball';
  seq: number;
  ball: BallEvent;
}
