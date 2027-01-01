<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { appPrompt } from "$/stores/prompt";
  import { Toasts } from "$/utils/toasts";
  import PasswordSetup from "../components/PasswordSetup.svelte";
  import RecoveryCodes from "../components/RecoveryCodes.svelte";
  import { auth, deviceName, type Account } from "../core/auth.svelte";

  let account = $state<Account | null>(null);
  let name = $state("");
  let setup = $state(false);
  let codes = $state<string[] | null>(null);
  let busy = $state(false);

  const when = (d: string) => new Date(d).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" });

  const load = async () => {
    account = await auth.account();
    name = account.user.display_name;
  };
  const run = async (action: () => Promise<unknown>, done = "") => {
    busy = true;
    try {
      await action();
      await load();
      if (done) Toasts.message(done);
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };
  onMount(() => run(async () => {}));

  const sure = async (title: string, message: string) =>
    (await appConfirm({ title, message, buttons: ["yes", "no"], defaultButton: "no" })) === "yes";

  const addPasskey = async () => {
    // erst bestätigen, dann nach dem Namen fragen: Safari legt Passkeys nur direkt nach einem Tippen an
    try {
      await auth.ensureFresh();
    } catch (e) {
      Toasts.error(e);
      return;
    }
    const label = await appPrompt({ title: "Passkey hinzufügen", message: "Name des Geräts oder Passwort-Managers", defaultValue: deviceName(navigator.userAgent) });
    if (label?.trim()) await run(() => auth.addPasskey(label.trim()), "Passkey angelegt");
  };
  const removePasskey = async (id: number, label: string) => {
    if (await sure("Passkey entfernen?", `Mit „${label}“ ist danach keine Anmeldung mehr möglich.`)) await run(() => auth.removePasskey(id));
  };
  const removePassword = async () => {
    if (await sure("Passwort entfernen?", "Anmelden geht danach nur noch mit Passkey. Die Wiederherstellungscodes verfallen.")) await run(auth.removePassword);
  };
</script>

<div class="d-flex flex-wrap gap-2 align-items-center mb-3">
  <h2 class="h4 mb-0 me-auto"><MdIcon icon="account_circle" /> Mein Konto</h2>
  <button class="btn btn-outline-secondary" onclick={() => auth.logout().catch(Toasts.error)}><MdIcon icon="logout" /> Abmelden</button>
</div>

{#if account}
  <div class="card mb-3"><div class="card-body">
    <form class="row g-2 align-items-end" onsubmit={(e) => { e.preventDefault(); void run(() => auth.saveName(name), "Gespeichert"); }}>
      <div class="col-sm-6">
        <label class="form-label" for="ac-name">Name</label>
        <input id="ac-name" class="form-control" maxlength="100" bind:value={name} required />
      </div>
      <div class="col-auto"><button class="btn btn-success" disabled={busy || name === account.user.display_name}><MdIcon icon="save" /> Speichern</button></div>
    </form>
    <div class="small text-secondary mt-2">Benutzername: {account.user.username}{account.user.role === "admin" ? " · Administrator" : ""}</div>
  </div></div>

  <div class="card mb-3"><div class="card-body">
    <h3 class="h6">Passkeys</h3>
    <p class="small text-secondary">Anmelden mit Fingerabdruck, Gesicht oder PIN. Am besten auf zwei Geräten anlegen, falls eines verloren geht.</p>
    <ul class="list-group mb-3">
      {#each account.passkeys as p (p.id)}
        <li class="list-group-item d-flex align-items-center gap-2">
          <MdIcon icon="key" />
          <div class="me-auto">{p.name}<div class="small text-secondary">angelegt {when(p.created_at)}{p.last_used ? `, zuletzt ${when(p.last_used)}` : ""}</div></div>
          <button class="btn btn-sm btn-outline-danger" aria-label="{p.name} entfernen" disabled={busy} onclick={() => removePasskey(p.id, p.name)}><MdIcon icon="delete" /></button>
        </li>
      {:else}
        <li class="list-group-item text-secondary">Noch keiner</li>
      {/each}
    </ul>
    {#if auth.passkeysHere}
      <button class="btn btn-success" disabled={busy} onclick={addPasskey}><MdIcon icon="add" /> Passkey hinzufügen</button>
    {:else}
      <div class="small text-secondary">Passkeys gehen nur unter der festen https-Adresse{auth.state?.origin ? ` ${auth.state.origin}` : " (Einstellungen → Lagerverwaltung → Adresse für QR-Codes und Passkeys)"}.</div>
    {/if}
  </div></div>

  <div class="card mb-3"><div class="card-body">
    <h3 class="h6">Passwort und Code-App</h3>
    {#if codes}
      <RecoveryCodes {codes} onDone={() => (codes = null)} />
    {:else if setup}
      <div style="max-width: 24rem">
        <PasswordSetup username={account.user.username} begin={auth.accountTotp} submit={auth.setPassword}
          onDone={() => { setup = false; void run(async () => {}); }} onCancel={() => (setup = false)} />
      </div>
    {:else if account.has_password}
      <p class="small text-secondary">Eingerichtet, noch {account.recovery_left} Wiederherstellungscodes übrig.</p>
      <div class="d-flex flex-wrap gap-2">
        <button class="btn btn-outline-secondary" onclick={() => (setup = true)}>Neu einrichten</button>
        <button class="btn btn-outline-secondary" disabled={busy} onclick={() => run(async () => (codes = await auth.newRecoveryCodes()))}>Neue Wiederherstellungscodes</button>
        {#if account.passkeys.length}<button class="btn btn-outline-danger" disabled={busy} onclick={removePassword}>Entfernen</button>{/if}
      </div>
    {:else}
      <p class="small text-secondary">Nicht eingerichtet. Nützlich für Geräte, die keine Passkeys können.</p>
      <button class="btn btn-outline-secondary" onclick={() => (setup = true)}>Einrichten</button>
    {/if}
  </div></div>

  <div class="card mb-3"><div class="card-body">
    <h3 class="h6">Angemeldete Geräte</h3>
    <ul class="list-group mb-3">
      {#each account.sessions as s (s.id)}
        <li class="list-group-item d-flex align-items-center gap-2">
          <div class="me-auto">{deviceName(s.user_agent)}{#if s.current}<span class="badge text-bg-success ms-2">dieses Gerät</span>{/if}
            <div class="small text-secondary">{s.ip} · zuletzt {when(s.seen)}</div></div>
          {#if !s.current}<button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => run(() => auth.endSession(s.id))}>Abmelden</button>{/if}
        </li>
      {/each}
    </ul>
    {#if account.sessions.length > 1}<button class="btn btn-outline-secondary" disabled={busy} onclick={() => run(auth.endOtherSessions)}>Alle anderen abmelden</button>{/if}
  </div></div>
{/if}
