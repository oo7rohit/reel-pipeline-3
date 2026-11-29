import {loadFont as loadInter} from '@remotion/google-fonts/Inter';
import {loadFont as loadJetBrainsMono} from '@remotion/google-fonts/JetBrainsMono';

let fontsLoaded = false;

export function loadFonts(): void {
  if (fontsLoaded) return;
  fontsLoaded = true;

  loadInter('normal', {
    weights: ['500', '700', '800'],
    subsets: ['latin'],
  });

  loadJetBrainsMono('normal', {
    weights: ['500', '700'],
    subsets: ['latin'],
  });
}
