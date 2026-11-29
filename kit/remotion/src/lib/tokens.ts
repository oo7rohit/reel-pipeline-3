import rawTokens from './style_tokens.json' with {type: 'json'};

export type StyleTokens = typeof rawTokens;

export const TOKENS: StyleTokens = rawTokens;
export const STYLE_PACK: string = rawTokens.style_pack;
export const CANVAS = rawTokens.canvas;
export const C = rawTokens.color;

export const FONT = {
  sans: rawTokens.font.sans,
  mono: rawTokens.font.mono,
  label: rawTokens.font.weight_label,
  headline: rawTokens.font.weight_headline,
} as const;

export const SIZE = {
  headlineMin: rawTokens.size_px.headline_min,
  headlineMax: rawTokens.size_px.headline_max,
  label: rawTokens.size_px.label,
  unit: rawTokens.size_px.unit,
  min: rawTokens.size_px.min,
} as const;

export const SAFE = {
  x0: rawTokens.safe_zone_px.visual.x0,
  x1: rawTokens.safe_zone_px.visual.x1,
  y0: rawTokens.safe_zone_px.visual.y0,
  y1: rawTokens.safe_zone_px.visual.y1,
  upperX0: rawTokens.safe_zone_px.upper_centered.x0,
  upperX1: rawTokens.safe_zone_px.upper_centered.x1,
  upperY1: rawTokens.safe_zone_px.upper_centered.y1,
  captionY0: rawTokens.safe_zone_px.captions.y0,
  captionY1: rawTokens.safe_zone_px.captions.y1,
  uiTopY: rawTokens.safe_zone_px.ui_top_y,
  uiBottomY: rawTokens.safe_zone_px.ui_bottom_y,
} as const;
