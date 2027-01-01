<script lang="ts">
  /** Passkey oder Passwort + Code; zum Anmelden und zum Bestätigen heikler Aktionen */
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { auth } from "../core/auth.svelte";

  interface Props {
    /** ohne Benutzername: der Angemeldete bestätigt nur */
    withName?: boolean;
    label: string;
    onPasskey: () => Promise<void>;
    onPassword: (username: string, password: string, code: string) => Promise<void>;
  }
  let { withName = true, label, onPasskey, onPassword }: Props = $props();

  const uid = $props.id();
  let username = $state("");
  let password = $state("");
  let code = $state("");
  let busy = $state(false);
  let error = $state("");

  const run = async (action: () => Promise<void>) => {
    busy = true;
    error = "";
    try {
      await action();
    } catch (e) {
      error = e instanceof Error ? e.message : `${e}`;
      code = "";
    } finally {
      busy = false;
    }
  };
</script>

{#if error}<div class="alert alert-danger py-2" role="alert">{error}</div>{/if}
{#if auth.passkeysHere}
  <button class="btn btn-success w-100" disabled={busy} onclick={() => run(onPasskey)}><MdIcon icon="fingerprint" /> Mit Passkey {label.toLowerCase()}</button>
  <div class="text-center small text-secondary my-3">oder mit Passwort</div>
{:else if auth.state?.origin}
  <p class="small text-secondary">Passkeys gehen nur unter <a href={auth.state.origin}>{auth.state.origin}</a>.</p>
{/if}
<form onsubmit={(e) => { e.preventDefault(); void run(() => onPassword(username, password, code)); }}>
  {#if withName}
    <label class="form-label" for="{uid}-name">Benutzername</label>
    <input id="{uid}-name" class="form-control mb-3" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="40" bind:value={username} required />
  {:else}
    <input type="text" hidden autocomplete="username" value={auth.user?.username ?? ""} readonly />
  {/if}
  <label class="form-label" for="{uid}-pw">Passwort</label>
  <input id="{uid}-pw" type="password" class="form-control mb-3" autocomplete="current-password" maxlength="200" bind:value={password} required />
  <label class="form-label" for="{uid}-code">Code aus der App</label>
  <input id="{uid}-code" class="form-control" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="20" bind:value={code} required />
  <div class="form-text mb-3">6 Ziffern, oder einer der Wiederherstellungscodes.</div>
  <button class="btn w-100 {auth.passkeysHere ? 'btn-outline-secondary' : 'btn-success'}" disabled={busy}>
    {#if busy}<span class="spinner-border spinner-border-sm"></span>{/if} {label}
  </button>
</form>
