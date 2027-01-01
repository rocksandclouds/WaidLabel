<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { auth, type AuthEvent, type UserInfo } from "../core/auth.svelte";

  const ACTIONS: Record<string, string> = {
    login: "Angemeldet", login_failed: "Anmeldung fehlgeschlagen", confirm_failed: "Bestätigung fehlgeschlagen",
    password_set: "Passwort eingerichtet", password_removed: "Passwort entfernt", recovery_new: "Neue Wiederherstellungscodes",
    passkey_added: "Passkey angelegt", passkey_removed: "Passkey entfernt", user_created: "Eingeladen", user_changed: "Geändert",
    user_deleted: "Gelöscht", link_created: "Link erstellt",
  };

  let users = $state<UserInfo[]>([]);
  let events = $state<AuthEvent[] | null>(null);
  let link = $state<{ name: string; url: string; expires: string } | null>(null);
  let name = $state("");
  let username = $state("");
  let role = $state("user");
  let busy = $state(false);

  const when = (d: string) => new Date(d).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" });
  const load = async () => (users = await auth.users());
  const run = async (action: () => Promise<unknown>) => {
    busy = true;
    try {
      await action();
      await load();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };
  onMount(() => run(async () => {}));

  const showLink = (who: string, l: { token: string; expires: string }) =>
    (link = { name: who, url: `${auth.state?.origin || location.origin}/#/einladung/${l.token}`, expires: l.expires });

  const invite = (e: Event) => {
    e.preventDefault();
    void run(async () => {
      const r = await auth.createUser(username, name, role);
      showLink(r.user.display_name, r.link);
      name = username = "";
      role = "user";
    });
  };
  const sure = async (title: string, message: string) =>
    (await appConfirm({ title, message, buttons: ["yes", "no"], defaultButton: "no" })) === "yes";

  const reset = async (u: UserInfo) => {
    if (u.last_login && !(await sure("Neuen Link erstellen?", `${u.display_name} richtet damit den Zugang neu ein. Der bisherige gilt, bis der Link verwendet wird.`))) return;
    await run(async () => showLink(u.display_name, await auth.userLink(u.id)));
  };
  const remove = async (u: UserInfo) => {
    if (await sure("Benutzer löschen?", `Das Konto von ${u.display_name} wird gelöscht.`)) await run(() => auth.deleteUser(u.id));
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link!.url);
      Toasts.message("Kopiert");
    } catch (e) {
      Toasts.error(e);
    }
  };
  const share = () => void navigator.share({ title: "Einladung zu WaidLabel", url: link!.url }).catch(() => {});
</script>

<h2 class="h4 mb-3"><MdIcon icon="group" /> Benutzer</h2>

{#if auth.state?.untrusted_proxy}
  <div class="alert alert-warning">
    Dem Reverse Proxy <strong>{auth.state.untrusted_proxy}</strong> wird noch nicht vertraut. Alle Anmeldungen scheinen von ihm zu kommen, eine Sperre nach
    Fehlversuchen träfe deshalb alle. In <code>/opt/waidlabel/.env</code> eintragen und den Dienst neu starten:
    <code class="d-block mt-1">WAIDLABEL_TRUSTED_PROXIES={auth.state.untrusted_proxy}</code>
  </div>
{/if}

{#if link}
  <div class="alert alert-success">
    <div class="mb-2">Link für <strong>{link.name}</strong>, einmal verwendbar bis {when(link.expires)}. Er wird nur jetzt angezeigt; wer ihn hat, bekommt den Zugang.</div>
    <input class="form-control form-control-sm mb-2" readonly value={link.url} aria-label="Einladungslink" onfocus={(e) => e.currentTarget.select()} />
    <div class="d-flex gap-2">
      {#if window.isSecureContext}<button class="btn btn-sm btn-success" onclick={copy}><MdIcon icon="content_copy" /> Kopieren</button>{/if}
      {#if "share" in navigator}<button class="btn btn-sm btn-outline-secondary" onclick={share}><MdIcon icon="share" /> Teilen</button>{/if}
      <button class="btn btn-sm btn-outline-secondary ms-auto" onclick={() => (link = null)}>Schließen</button>
    </div>
  </div>
{/if}

<div class="list-group mb-4">
  {#each users as u (u.id)}
    {@const self = u.id === auth.user?.id}
    <div class="list-group-item d-flex flex-wrap align-items-center gap-2">
      <div class="me-auto" class:opacity-50={!u.active}>
        <span class="fw-semibold">{u.display_name}</span> <span class="text-secondary">{u.username}</span>
        {#if u.role === "admin"}<span class="badge text-bg-success">Administrator</span>{/if}
        {#if !u.active}<span class="badge text-bg-secondary">gesperrt</span>{/if}
        <div class="small text-secondary">
          {u.last_login ? `zuletzt ${when(u.last_login)}` : "noch nie angemeldet"}{u.link_expires ? ` · Link offen bis ${when(u.link_expires)}` : ""}
        </div>
      </div>
      {#if !self}
        <div class="d-flex flex-wrap gap-1">
          {#if u.active}<button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => reset(u)}><MdIcon icon="link" /> Link</button>{/if}
          <button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => run(() => auth.updateUser(u.id, { role: u.role === "admin" ? "user" : "admin" }))}>
            {u.role === "admin" ? "Administrator entziehen" : "Zum Administrator"}
          </button>
          <button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => run(() => auth.updateUser(u.id, { active: !u.active }))}>{u.active ? "Sperren" : "Entsperren"}</button>
          <button class="btn btn-sm btn-outline-danger" disabled={busy} aria-label="{u.display_name} löschen" onclick={() => remove(u)}><MdIcon icon="delete" /></button>
        </div>
      {/if}
    </div>
  {/each}
</div>

<div class="card mb-3"><div class="card-body">
  <h3 class="h6">Einladen</h3>
  <form class="row g-2 align-items-end" onsubmit={invite}>
    <div class="col-sm-4"><label class="form-label" for="us-name">Name</label><input id="us-name" class="form-control" maxlength="100" autocomplete="off" bind:value={name} required /></div>
    <div class="col-sm-3"><label class="form-label" for="us-user">Benutzername</label><input id="us-user" class="form-control" maxlength="40" autocomplete="off" autocapitalize="off" spellcheck="false" bind:value={username} required /></div>
    <div class="col-sm-3"><label class="form-label" for="us-role">Rolle</label><select id="us-role" class="form-select" bind:value={role}><option value="user">Benutzer</option><option value="admin">Administrator</option></select></div>
    <div class="col-sm-2"><button class="btn btn-success w-100" disabled={busy}>Einladen</button></div>
  </form>
  <div class="form-text">Du bekommst einen Link zum Weitergeben. Administratoren verwalten Benutzer, Einstellungen und Sicherungen.</div>
</div></div>

<details class="card" ontoggle={(e) => { if (e.currentTarget.open) void run(async () => (events = await auth.events())); }}>
  <summary class="card-header">Protokoll der Anmeldungen</summary>
  <div class="table-responsive">
    <table class="table table-sm small mb-0">
      <thead><tr><th>Zeit</th><th>Benutzer</th><th>Ereignis</th><th>Absender</th></tr></thead>
      <tbody>
        {#each events ?? [] as e (e.id)}
          <tr class:table-warning={e.action.endsWith("_failed")}><td class="text-nowrap">{when(e.at)}</td><td>{e.name}</td><td>{ACTIONS[e.action] ?? e.action}{e.detail ? ` (${e.detail})` : ""}</td><td>{e.ip}</td></tr>
        {/each}
      </tbody>
    </table>
  </div>
</details>
