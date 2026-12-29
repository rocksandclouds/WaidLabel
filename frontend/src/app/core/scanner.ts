/** Lager-Code aus einem QR-Inhalt (Link mit beliebiger Adresse) oder einer Eingabe; sonst null */
export const parseCode = (text: string): string | null => {
  const m = /^(?:.*\/s\/)?([2-9A-HJKMNP-Z]{6})\/?$/i.exec(text.trim());
  return m ? m[1].toUpperCase() : null;
};

/**
 * Meldet einen Code nur einmal, solange er im Bild ist. Erst nach `gapMs` ohne ihn zählt er wieder –
 * so lassen sich gleiche Wurst-Packungen nacheinander scannen, ohne eine doppelt zu buchen.
 */
export class ScanGate {
  private seen = new Map<string, number>();
  constructor(private gapMs = 1500) {}

  accept(code: string, now: number): boolean {
    const last = this.seen.get(code);
    this.seen.set(code, now);
    return last === undefined || now - last > this.gapMs;
  }
}

let audio: AudioContext | null = null;
/** iOS gibt Ton nur frei, wenn er durch eine Berührung gestartet wurde */
export const unlockSound = () => {
  try {
    audio ??= new AudioContext();
    void audio.resume();
  } catch {
    /* ohne Ton */
  }
};

/** kurzer hoher Ton = gebucht, tiefer = Hinweis */
export const beep = (ok: boolean) => {
  navigator.vibrate?.(ok ? 60 : [80, 60, 80]);
  if (audio?.state !== "running") return;
  const osc = audio.createOscillator();
  const gain = audio.createGain();
  osc.frequency.value = ok ? 1200 : 300;
  gain.gain.value = 0.15;
  osc.connect(gain).connect(audio.destination);
  osc.start();
  osc.stop(audio.currentTime + (ok ? 0.12 : 0.35));
};
