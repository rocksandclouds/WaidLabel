<script lang="ts">
  /** Ziel der Einladungs- und Rücksetz-Links: Zugang einrichten */
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import AuthCard from "../components/AuthCard.svelte";
  import PasswordSetup from "../components/PasswordSetup.svelte";
  import { auth } from "../core/auth.svelte";

  let { token }: { token: string } = $props();
  const uid = $props.id();
  let username = $state("");
  let displayName = $state("");
  let first = $state(true);
  let ready = $state(false);
  let invalid = $state("");
  let error = $state("");
  let busy = $state(false);
  let withPassword = $state(false);
  let form = $state<HTMLFormElement>();

  const message = (e: unknown) => (e instanceof Error ? e.message : `${e}`);
  const profile = () => ({ token, username: username.trim().toLowerCase(), display_name: displayName });

  onMount(async () => {
    try {
      ({ username, display_name: displayName, first } = await auth.linkInfo(token));
      ready = true;
    } catch (e) {
      invalid = message(e);
    }
  });

  const finish = async () => {
    // der Link ist verbraucht und soll nicht im Verlauf stehen bleiben
    location.replace("#/");
    await auth.load();
  };
  const passkey = async () => {
    if (!form?.reportValidity()) return;
    busy = true;
    error = "";
    try {
      await auth.linkPasskey(profile());
      await finish();
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  };
</script>

<AuthCard title={first ? "Willkommen bei WaidLabel" : "Zugang neu einrichten"}>
  {#if invalid}
    <div class="alert alert-warning">{invalid}</div>
    <p class="small text-secondary">Einen neuen Link bekommst du vom Administrator.</p>
    <a class="btn btn-outline-secondary" href="#/">Zur Anmeldung</a>
  {:else if ready}
    {#if withPassword}
      <PasswordSetup
        {username} begin={() => auth.linkTotp(profile())}
        submit={(password, challenge, code) => auth.linkPassword(profile(), password, challenge, code)}
        onDone={finish} onCancel={() => (withPassword = false)} />
    {:else}
      {#if !first}<p class="small">Der bisherige Zugang gilt danach nicht mehr, alle Geräte werden abgemeldet.</p>{/if}
      {#if error}<div class="alert alert-danger py-2" role="alert">{error}</div>{/if}
      <form bind:this={form} onsubmit={(e) => e.preventDefault()}>
        <label class="form-label" for="{uid}-name">Name</label>
        <input id="{uid}-name" class="form-control mb-3" autocomplete="name" maxlength="100" bind:value={displayName} required />
        <label class="form-label" for="{uid}-user">Benutzername</label>
        <input id="{uid}-user" class="form-control" autocomplete="username" autocapitalize="off" spellcheck="false" pattern="[A-Za-z0-9][A-Za-z0-9._\-]+" maxlength="40" bind:value={username} readonly={!first} required />
        <div class="form-text mb-3">Kleinbuchstaben, Ziffern, Punkt und Bindestrich.</div>
        {#if auth.passkeysHere}
          <button type="button" class="btn btn-success w-100" disabled={busy} onclick={passkey}><MdIcon icon="fingerprint" /> Passkey anlegen</button>
          <div class="form-text mb-3">Empfohlen: Anmelden mit Fingerabdruck, Gesicht oder PIN des Geräts.</div>
        {/if}
        <button type="button" class="btn w-100 {auth.passkeysHere ? 'btn-outline-secondary' : 'btn-success'}" onclick={() => { if (form?.reportValidity()) withPassword = true; }}>
          <MdIcon icon="password" /> Passwort und Code-App verwenden
        </button>
      </form>
    {/if}
  {:else}
    <span class="spinner-border spinner-border-sm" role="status"></span>
  {/if}
</AuthCard>
