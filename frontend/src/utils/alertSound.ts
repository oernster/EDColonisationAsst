/**
 * One short tone for an alert banner (FR-053), made with Web Audio so no sound
 * file ships. A browser may hold audio until the page has been tapped; then
 * the tone is skipped silently, since the banner itself still shows.
 */

const TONE_HZ = 880;
const TONE_SECONDS = 0.25;
const TONE_GAIN = 0.2;

type AudioContextConstructor = new () => AudioContext;

let context: AudioContext | null = null;

const audioContext = (): AudioContext | null => {
  if (context) {
    return context;
  }
  const scope = window as unknown as {
    AudioContext?: AudioContextConstructor;
    webkitAudioContext?: AudioContextConstructor;
  };
  const Constructor = scope.AudioContext ?? scope.webkitAudioContext;
  context = Constructor ? new Constructor() : null;
  return context;
};

export const playAlertTone = (): void => {
  try {
    const audio = audioContext();
    if (!audio) {
      return;
    }
    void audio.resume().catch(() => undefined);
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    oscillator.frequency.value = TONE_HZ;
    gain.gain.value = TONE_GAIN;
    oscillator.connect(gain);
    gain.connect(audio.destination);
    oscillator.start();
    oscillator.stop(audio.currentTime + TONE_SECONDS);
  } catch {
    // No audio device or audio refused: the banner is the alert.
  }
};
