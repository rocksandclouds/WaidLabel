<script lang="ts">
  /** Passwort wählen, Code-App verbinden, Wiederherstellungscodes zeigen */
  import qrcode from "qrcode-generator";
  import type { TotpSetup } from "../core/auth.svelte";
  import RecoveryCodes from "./RecoveryCodes.svelte";

  interface Props {
    username: string;
    begin: () => Promise<TotpSetup>;
    submit: (password: string, challenge: string, code: string) => Promise<string[]>;
    onDone: () => void;
    onCancel: () => void;
  }
  let { username, begin, submit, onDone, onCancel }: Props = $props();

  const uid = $props.id();
  let password = $state("");
  let repeat = $state("");
  let code = $state("");
  let totp = $state<TotpSetup | null>(null);
  let codes = $state<string[] | null>(null);
  let busy = $state(false);
  let error = $state("");

  const qr = $derived.by(() => {
    if (!totp) return "";
    const q = qrcode(0, "M");
    q.addData(totp.uri);
    q.make();
    return q.createDataURL(5, 20);
  });

  const next = async (e: Event) => {
    e.preventDefault();
    error = "";
    if (!totp && password !== repeat) {
      error = "Die Passwörter sind nicht gleich";
      return;
    }
    busy = true;
    try {
      if (totp) codes = await submit(password, totp.challenge, code);
      else totp = await begin();
    } catch (err) {
      error = err instanceof Error ? err.message : `${err}`;
      code = "";
    } finally {
      busy = false;
    }
  };
</script>

{#if codes}
  <RecoveryCodes {codes} {onDone} />
{:else}
  <form onsubmit={next}>
    {#if error}<div class="alert alert-danger py-2" role="alert">{error}</div>{/if}
    <input type="text" hidden autocomplete="username" value={username} readonly />
    {#if !totp}
      <label class="form-label" for="{uid}-pw">Passwort</label>
      <input id="{uid}-pw" type="password" class="form-control" autocomplete="new-password" minlength="12" maxlength="200" bind:value={password} required />
      <div class="form-text mb-3">Mindestens 12 Zeichen, am besten ein ganzer Satz.</div>
      <label class="form-label" for="{uid}-pw2">Passwort wiederholen</label>
      <input id="{uid}-pw2" type="password" class="form-control mb-3" autocomplete="new-password" maxlength="200" bind:value={repeat} required />
    {:else}
      <p class="small">Scanne den Code mit einer Authenticator-App, z. B. Aegis, 2FAS, Google Authenticator oder deinem Passwort-Manager.</p>
      <div class="text-center mb-2"><img src={qr} alt="QR-Code für die Code-App" class="rounded border" style="width: 200px; image-rendering: pixelated" /></div>
      <p class="small text-secondary text-break">
        Auf diesem Gerät: <a href={totp.uri}>App öffnen</a> oder Schlüssel eintippen: <code>{totp.secret}</code>
      </p>
      <label class="form-label" for="{uid}-code">Code aus der App</label>
      <input id="{uid}-code" class="form-control mb-3" inputmode="numeric" autocomplete="one-time-code" maxlength="7" bind:value={code} required />
    {/if}
    <div class="d-flex gap-2">
      <button class="btn btn-success" disabled={busy}>{totp ? "Einrichten" : "Weiter"}</button>
      <button type="button" class="btn btn-outline-secondary" onclick={onCancel}>Abbrechen</button>
    </div>
  </form>
{/if}
