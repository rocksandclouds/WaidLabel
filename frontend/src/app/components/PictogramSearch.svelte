<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { SEARCH_SOURCES, searchPictograms, type SearchHit, type SearchSourceId } from "../core/pictogramSearch";
  import type { PictogramSource } from "../core/pictograms";

  interface Props {
    onAdopt: (name: string, data: string, source: PictogramSource) => Promise<void>;
    onClose: () => void;
  }
  let { onAdopt, onClose }: Props = $props();

  let source = $state<SearchSourceId>("game-icons");
  let query = $state("");
  let hits = $state<SearchHit[]>([]);
  let searched = $state(false);
  let busy = $state(false);
  let selected = $state<SearchHit | null>(null);
  let name = $state("");
  let adopting = $state(false);

  const hint = $derived(SEARCH_SOURCES.find((s) => s.id === source)!.hint);

  const search = async () => {
    if (!query.trim()) return;
    busy = true;
    selected = null;
    try {
      hits = await searchPictograms(source, query);
      searched = true;
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };

  const setSource = (id: SearchSourceId) => {
    source = id;
    hits = [];
    searched = false;
    selected = null;
    if (query.trim()) search();
  };

  const select = (hit: SearchHit) => {
    selected = hit;
    name = query.trim() ? query.trim().replace(/^./, (c) => c.toLocaleUpperCase("de")) : hit.title;
  };

  const adopt = async () => {
    if (!selected || !name.trim()) return;
    adopting = true;
    try {
      await onAdopt(name.trim(), await selected.load(), $state.snapshot(selected.source));
      Toasts.message(`Piktogramm „${name.trim()}“ übernommen`);
      selected = null;
    } catch (e) {
      Toasts.error(e);
    } finally {
      adopting = false;
    }
  };
</script>

<div class="card mb-3">
  <div class="card-header d-flex align-items-center py-2">
    <MdIcon icon="travel_explore" />&nbsp;<b>Piktogramme online suchen</b>
    <button class="btn-close ms-auto" aria-label="Schließen" onclick={onClose}></button>
  </div>
  <div class="card-body">
    <div class="btn-group btn-group-sm mb-2 flex-wrap">
      {#each SEARCH_SOURCES as s (s.id)}
        <button class="btn {source === s.id ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => setSource(s.id)}>{s.label}</button>
      {/each}
    </div>
    <form class="input-group input-group-sm mb-1" onsubmit={(e) => { e.preventDefault(); search(); }}>
      <input class="form-control" bind:value={query} placeholder="Suchbegriff, z. B. deer" aria-label="Suchbegriff" />
      <button class="btn btn-primary" type="submit" disabled={busy || !query.trim()}>
        {#if busy}<span class="spinner-border spinner-border-sm"></span>{:else}<MdIcon icon="search" />{/if} Suchen
      </button>
    </form>
    <div class="small text-secondary mb-2">{hint}</div>

    {#if selected}
      <div class="border rounded p-2 mb-2 d-flex flex-wrap gap-3 align-items-center">
        <img class="wl-pic" src={selected.preview} alt={selected.title} style="height: 4rem; width: 4rem; object-fit: contain" />
        <div class="flex-grow-1" style="min-width: 12rem">
          <label class="form-label small mb-1" for="picname">Name (wird auch Suchbegriff)</label>
          <input id="picname" class="form-control form-control-sm mb-1" bind:value={name} />
          <div class="small text-secondary">
            {[selected.source.site, selected.source.author, selected.source.license].filter(Boolean).join(" · ")}
            {#if selected.source.url}· <a href={selected.source.url} target="_blank" rel="noreferrer">Quelle</a>{/if}
          </div>
        </div>
        <div class="d-flex gap-2">
          <button class="btn btn-sm btn-success" onclick={adopt} disabled={adopting || !name.trim()}>
            {#if adopting}<span class="spinner-border spinner-border-sm"></span>{:else}<MdIcon icon="add" />{/if} Übernehmen
          </button>
          <button class="btn btn-sm btn-outline-secondary" onclick={() => (selected = null)}>Abbrechen</button>
        </div>
      </div>
    {/if}

    <div class="d-flex flex-wrap gap-1" style="max-height: 22rem; overflow-y: auto">
      {#each hits as hit (hit.id)}
        <button
          class="btn p-1 {selected?.id === hit.id ? 'btn-primary' : 'btn-outline-secondary'}"
          title="{hit.title} ({hit.source.site}{hit.source.license ? `, ${hit.source.license}` : ''})"
          onclick={() => select(hit)}>
          <img class="wl-pic" src={hit.preview} alt={hit.title} loading="lazy" style="height: 3rem; width: 3rem; object-fit: contain" />
        </button>
      {:else}
        {#if searched}<span class="small fst-italic text-secondary">keine Treffer – evtl. englischen Begriff versuchen</span>{/if}
      {/each}
    </div>
  </div>
</div>
