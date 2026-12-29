<script lang="ts">
  /** Kamerabild mit QR-Erkennung und Eingabefeld für den Code (Etiketten ohne QR-Code). */
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { beep, parseCode, ScanGate, unlockSound } from "../core/scanner";

  interface Props {
    onCode: (code: string) => void;
    /** Kamera läuft weiter, erkannte Codes werden aber nicht gemeldet */
    paused?: boolean;
  }
  let { onCode, paused = false }: Props = $props();

  let video = $state<HTMLVideoElement>();
  let running = $state(false);
  let error = $state("");
  let hasTorch = $state(false);
  let torch = $state(false);
  let manual = $state("");
  /** kurz grün umrandet, wenn ein Code erkannt wurde */
  let flash = $state(false);

  let stream: MediaStream | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let destroyed = false;
  const gate = new ScanGate();
  const foreign = new ScanGate(5000);
  const canvas = document.createElement("canvas");

  const stop = () => {
    clearTimeout(timer);
    stream?.getTracks().forEach((t) => t.stop());
    stream = null;
    running = false;
    torch = false;
  };

  const start = async () => {
    error = "";
    unlockSound();
    if (!navigator.mediaDevices?.getUserMedia) {
      error = window.isSecureContext
        ? "Dieser Browser gibt die Kamera nicht frei."
        : "Die Kamera geht nur über HTTPS. Den Code unten eintippen geht trotzdem.";
      return;
    }
    try {
      const [{ default: jsQR }, media] = await Promise.all([
        import("jsqr"),
        navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        }),
      ]);
      if (destroyed || !video) {
        media.getTracks().forEach((t) => t.stop());
        return;
      }
      stop();
      stream = media;
      video.srcObject = media;
      await video.play();
      running = true;
      const track = media.getVideoTracks()[0];
      hasTorch = !!(track.getCapabilities?.() as { torch?: boolean } | undefined)?.torch;
      // z. B. Anruf oder andere App übernimmt die Kamera
      track.addEventListener("ended", stop);
      loop(jsQR);
    } catch (e) {
      stop();
      error = (e as Error).name === "NotAllowedError"
        ? "Kein Zugriff auf die Kamera. Bitte in den Browser-Einstellungen für diese Seite erlauben."
        : `Kamera nicht verfügbar: ${(e as Error).message}`;
    }
  };

  /** mittleres Quadrat des Bilds auswerten (entspricht der Anzeige) */
  const loop = (jsQR: typeof import("jsqr").default) => {
    if (!stream || !video) return;
    const side = Math.min(video.videoWidth, video.videoHeight);
    if (side && !paused) {
      const size = Math.min(side, 720);
      canvas.width = canvas.height = size;
      const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
      ctx.drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, size, size);
      const hit = jsQR(ctx.getImageData(0, 0, size, size).data, size, size, { inversionAttempts: "dontInvert" });
      if (hit?.data) report(hit.data);
    }
    timer = setTimeout(() => loop(jsQR), 100);
  };

  const report = (text: string) => {
    const code = parseCode(text);
    const now = performance.now();
    if (!code) {
      if (foreign.accept(text, now)) {
        beep(false);
        Toasts.message("Das ist kein WaidLabel-Code");
      }
      return;
    }
    if (!gate.accept(code, now)) return;
    flash = true;
    setTimeout(() => (flash = false), 350);
    onCode(code);
  };

  const toggleTorch = async () => {
    try {
      await stream?.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: !torch } as MediaTrackConstraintSet] });
      torch = !torch;
    } catch (e) {
      Toasts.error(e);
    }
  };

  const submit = (e: Event) => {
    e.preventDefault();
    const code = parseCode(manual);
    if (!code) {
      Toasts.error("Der Code hat 6 Zeichen, ohne 0, O, 1, I und L");
      return;
    }
    manual = "";
    onCode(code);
  };

  onMount(() => {
    void start();
    return () => {
      destroyed = true;
      stop();
    };
  });
</script>

<svelte:document onvisibilitychange={() => { if (document.hidden) stop(); }} />
<svelte:window onpointerdown={unlockSound} />

<div class="wl-scan mb-2" class:flash class:off={!running}>
  <!-- svelte-ignore a11y_media_has_caption -->
  <video bind:this={video} playsinline muted></video>
  {#if running}
    <div class="frame"></div>
    {#if hasTorch}
      <button class="btn btn-secondary torch" aria-pressed={torch} aria-label="Licht" onclick={toggleTorch}><MdIcon icon={torch ? "flashlight_off" : "flashlight_on"} /></button>
    {/if}
  {:else}
    <div class="msg">
      {#if error}<div class="mb-2">{error}</div>{/if}
      <button class="btn btn-success" onclick={start}><MdIcon icon="photo_camera" /> Kamera starten</button>
    </div>
  {/if}
</div>

<form class="input-group mb-3" onsubmit={submit}>
  <input class="form-control text-uppercase font-monospace" maxlength="6" autocapitalize="characters" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="Code eintippen" aria-label="Code eintippen" bind:value={manual} />
  <button class="btn btn-outline-secondary" disabled={manual.trim().length < 6}>OK</button>
</form>

<style>
  .wl-scan {
    position: relative;
    width: 100%;
    max-width: 26rem;
    max-height: 45vh;
    aspect-ratio: 1;
    margin-inline: auto;
    overflow: hidden;
    border-radius: 0.8rem;
    background: #000;
    outline: 3px solid transparent;
    transition: outline-color 0.15s;
  }
  .wl-scan.off {
    aspect-ratio: auto;
    min-height: 9rem;
    background: var(--bs-tertiary-bg);
  }
  .wl-scan.off video {
    display: none;
  }
  .wl-scan.flash {
    outline-color: var(--wl-green);
  }
  video {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .frame {
    position: absolute;
    inset: 20%;
    border: 2px solid rgba(255, 255, 255, 0.7);
    border-radius: 0.8rem;
    pointer-events: none;
  }
  .torch {
    position: absolute;
    right: 0.6rem;
    bottom: 0.6rem;
  }
  .msg {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 1rem;
    text-align: center;
  }
</style>
