<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import type { Member, StorageLocation, Store } from "../core/types";
  import StoreCard from "./StoreCard.svelte";

  let stores = $state<Store[]>([]);
  let places = $state<StorageLocation[]>([]);
  let members = $state<Member[]>([]);
  let newName = $state("");

  const own = $derived(stores.filter((s) => s.level === "own"));
  const shared = $derived(stores.filter((s) => s.level === "take" || s.level === "view"));

  const load = async () => {
    try {
      const [s, l, m] = await Promise.all([store.listStores(), store.listLocations(), store.listMembers()]);
      [stores, places] = [s, l];
      members = m.filter((x) => x.id !== auth.user?.id);
    } catch (e) {
      Toasts.error(e);
    }
  };
  onMount(load);

  const add = async (e: Event) => {
    e.preventDefault();
    const name = newName.trim();
    if (!name) return;
    try {
      await store.createStore({ name, share_all: null, shares: [] });
      newName = "";
    } catch (err) {
      Toasts.error(err);
    }
    await load();
  };
</script>

{#each own as s (s.id)}
  <StoreCard data={s} {places} {members} onChange={load} />
{/each}

{#if own.length}
  <section class="mb-4">
    <h3 class="h6 mb-1">Weiteres Lager</h3>
    <p class="small text-secondary mb-2">Zum Beispiel eine gemeinsame Wildkammer: anlegen, Orte eintragen und für alle freigeben.</p>
    <form class="input-group" onsubmit={add}>
      <input class="form-control" maxlength="100" placeholder="z. B. Wildkammer" aria-label="Name des neuen Lagers" bind:value={newName} />
      <button class="btn btn-success" disabled={!newName.trim()}><MdIcon icon="add" /> Anlegen</button>
    </form>
  </section>
{/if}

{#if shared.length}
  <section class="mb-4">
    <h3 class="h6">Für mich freigegeben</h3>
    <ul class="list-group">
      {#each shared as s (s.id)}
        <li class="list-group-item">
          <span class="fw-semibold">{s.name}</span>
          <span class="small text-secondary d-block">{s.owner} · {s.level === "take" ? "ansehen, entnehmen und einlagern" : "nur ansehen"}</span>
        </li>
      {/each}
    </ul>
  </section>
{/if}
