<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import SettingsSection from "./SettingsSection.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";

  let url = $state("");
  let batchStart = $state<number | null>(1);
  let dirty = $state(false);

  const apply = (s: { public_url: string; batch_start: number }) => {
    url = s.public_url;
    batchStart = s.batch_start;
    dirty = false;
  };

  onMount(async () => {
    try {
      apply(await store.getSettings());
    } catch (e) {
      Toasts.error(e);
    }
  });

  const save = async (e: Event) => {
    e.preventDefault();
    try {
      apply(await store.saveSettings({ public_url: url, batch_start: batchStart ?? 1 }));
      Toasts.message("Gespeichert");
    } catch (err) {
      Toasts.error(err);
    }
  };
</script>

<form onsubmit={save}>
  <SettingsSection id="stock" title="Lagerverwaltung">
    <div class="row g-3">
      <div class="col-md-8">
        <label class="form-label" for="st-url">Adresse für QR-Codes und Passkeys</label>
        <input id="st-url" class="form-control" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" maxlength="200" placeholder={location.origin} bind:value={url} oninput={() => (dirty = true)} />
        <div class="form-text">Leer = die Adresse, unter der WaidLabel beim Drucken geöffnet ist. Passkeys gelten nur unter dieser Adresse; nach einer Änderung müssen alle ihre Passkeys neu anlegen.</div>
      </div>
      <div class="col-md-4">
        <label class="form-label" for="st-batch">Erste Chargennummer</label>
        <input id="st-batch" type="number" min="1" step="1" class="form-control" bind:value={batchStart} oninput={() => (dirty = true)} required />
        <div class="form-text">Danach wird fortlaufend weitergezählt.</div>
      </div>
    </div>
    <button class="btn btn-success btn-sm mt-3" disabled={!dirty}><MdIcon icon="save" /> Speichern</button>
  </SettingsSection>
</form>
