import React from 'react';
import {Composition} from 'remotion';
import {FPS} from './lib/beats';
import {loadFonts} from './lib/fonts';
import type {PreviewEntry} from './lib/preview';
import {CANVAS} from './lib/tokens';

loadFonts();

interface WebpackRequireContext {
  keys(): string[];
  <T>(id: string): T;
}

declare const require: {
  context(directory: string, useSubdirectories: boolean, regExp: RegExp): WebpackRequireContext;
};

const previewCtx = require.context('./previews', false, /\.entry\.tsx$/);

const previews: PreviewEntry[] = previewCtx
  .keys()
  .sort()
  .map((key) => previewCtx<{default: PreviewEntry}>(key).default)
  .filter((entry): entry is PreviewEntry => Boolean(entry && entry.id && entry.component));

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {previews.map((entry) => (
        <Composition
          key={entry.id}
          id={entry.id}
          component={entry.component}
          durationInFrames={entry.durationInFrames}
          fps={entry.fps ?? FPS}
          width={entry.width ?? CANVAS.width}
          height={entry.height ?? CANVAS.height}
        />
      ))}
    </>
  );
};
