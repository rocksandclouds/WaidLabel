<script lang="ts">
  import { auth } from "../core/auth.svelte";
  import type { TemplateSummary } from "../core/types";

  interface Props {
    templates: TemplateSummary[];
    selected: number | null;
    onPick: (id: number) => void;
  }
  let { templates, selected, onPick }: Props = $props();
</script>

{#if templates.length === 0}
  <div class="alert alert-warning">
    Keine passenden Templates vorhanden.
    {#if auth.isAdmin}<a href="#/templates">Template anlegen</a>{:else}Ein Administrator kann welche anlegen.{/if}
  </div>
{/if}

<div class="wl-tpl-grid">
  {#each templates as t (t.id)}
    <button class="card text-start p-0 {t.id === selected ? 'border-success border-2' : ''}" onclick={() => onPick(t.id)}>
      <div class="thumb">
        {#if t.thumbnail}
          <img src={t.thumbnail} alt={t.name} />
        {:else}
          <span class="text-secondary small">keine Vorschau</span>
        {/if}
      </div>
      <div class="card-body py-2">
        <div class="fw-semibold">{t.name}</div>
        <div class="small text-secondary">
          {#if t.width_mm && t.height_mm}{t.width_mm} × {t.height_mm} mm{/if}
          {#if t.kind === "any"}· universell{/if}
        </div>
      </div>
    </button>
  {/each}
</div>

<style>
  .wl-tpl-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
    gap: 0.75rem;
  }
  .thumb {
    height: 7rem;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--bs-tertiary-bg);
    border-bottom: 1px solid var(--bs-border-color);
  }
  .thumb img {
    max-width: 90%;
    max-height: 90%;
    background: #fff;
    box-shadow: 0 0 0 1px #ccc;
  }
</style>
