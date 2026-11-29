import type React from 'react';

export type PreviewEntry = {
  id: string;
  component: React.FC;
  durationInFrames: number;
  width?: number;
  height?: number;
  fps?: number;
};
