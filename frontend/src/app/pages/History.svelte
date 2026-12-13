<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { formatDate, formatWeight, householdDateLine } from "../core/placeholders";
  import { KINDS, LABEL_KINDS } from "../core/kinds";
  import type { HouseholdJobData, LabelKind, MeatJobData, PrintJob, SausageJobData } from "../core/types";

  interface Props {
    limit?: number;
    compact?: boolean;
  }
  let { limit = 30, compact = false }: Props = $props();

  let items = $state<PrintJob[]>([]);
  let total = $state(0);
  let kind = $state<LabelKind | "">("");
  let q = $state("");
  let open = $state<number | null>(null);
  let loading = $state(false);

  const load = async (append = false) => {
    loading = true;
    try {
      const res = await store.listHistory({
        kind: kind || undefined,
        q: q.trim() || undefined,
        limit,
        offset: append ? items.length : 0,
      });
      items = append ? [...items, ...res.items] : res.items;
      total = res.total;
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  };

  const reprintHref = (job: PrintJob) => `#${KINDS[job.kind]?.route ?? "/"}?from=${job.id}`;

  const remove = async (job: PrintJob) => {
    const res = await appConfirm({ title: "Eintrag löschen?", message: job.title, buttons: ["yes", "no"] });
    if (res !== "yes") return;
    try {
      await store.deleteHistory(job.id);
      items = items.filter((i) => i.id !== job.id);
      total--;
    } catch (e) {
      Toasts.error(e);
    }
  };

  const when = (iso: string) =>
    new Date(iso).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" });

  let searchTimer: ReturnType<typeof setTimeout>;
  const onSearch = () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => load(), 300);
  };

  onMount(() => load());
</script>

{#if !compact}
  <h2 class="h4 mb-3"><MdIcon icon="history" /> Historie</h2>
  <div class="d-flex flex-wrap gap-2 mb-3">
    <div class="btn-group">
      <button class="btn {kind === '' ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => { kind = ""; load(); }}>Alle</button>
      {#each LABEL_KINDS as k (k)}
        <button class="btn {kind === k ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => { kind = k; load(); }}>{KINDS[k].label}</button>
      {/each}
    </div>
    <input class="form-control w-auto flex-grow-1" placeholder="Suchen …" bind:value={q} oninput={onSearch} />
  </div>
{/if}

{#if items.length === 0 && !loading}
  <div class="text-secondary fst-italic">Noch keine Labels gedruckt.</div>
{/if}

<div class="list-group">
  {#each items as job (job.id)}
    <div class="list-group-item">
      <div class="d-flex flex-wrap align-items-center gap-2">
        <span class="badge wl-badge-{job.kind}">{KINDS[job.kind]?.short ?? job.kind}</span>
        <button class="btn btn-link p-0 text-start text-decoration-none text-body flex-grow-1" style="min-width: 0" onclick={() => (open = open === job.id ? null : job.id)}>
          <div class="fw-semibold text-truncate">{job.title || "(ohne Titel)"}</div>
          <div class="small text-secondary">
            {when(job.created_at)}{#if job.production_date} · Prod. {formatDate(job.production_date)}{/if} · {job.label_count} Label(s)
            {#if job.template_name}· {job.template_name}{/if}
            {#if job.reprint_of}· Nachdruck{/if}
          </div>
        </button>
        <a class="btn btn-sm btn-success" href={reprintHref(job)}><MdIcon icon="print" /> Erneut drucken</a>
        {#if !compact}
          <button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => remove(job)}><MdIcon icon="delete" /></button>
        {/if}
      </div>
      {#if open === job.id}
        <div class="mt-2 small">
          {#if job.kind === "meat"}
            {@const d = job.data as MeatJobData}
            <div>Tierart: <b>{d.species}</b></div>
            <ul class="mb-0">
              {#each d.items as it, i (i)}
                <li>{it.cut}{it.weight_g ? ` / ${formatWeight(it.weight_g)}` : ""}{it.quantity > 1 ? ` (× ${it.quantity})` : ""}</li>
              {/each}
            </ul>
          {:else if job.kind === "household"}
            {@const d = job.data as HouseholdJobData}
            <ul class="mb-0">
              {#each d.items as it, i (i)}
                <li>
                  {it.name}{it.extra ? ` – ${it.extra}` : ""}{it.quantity > 1 ? ` (× ${it.quantity})` : ""}
                  {#if it.filled || it.best_before}<span class="text-secondary">· {householdDateLine(it.filled, it.best_before)}</span>{/if}
                </li>
              {/each}
            </ul>
          {:else}
            {@const d = job.data as SausageJobData}
            <div>{d.title} · {d.sausage_style || "ohne Zubereitung"} · {d.quantity} Stück{d.weight ? ` · ${d.weight}` : ""}</div>
            <div class="text-secondary">Zutaten: {d.ingredients || "–"}</div>
            {#if d.amounts?.some((x) => x.grams)}
              <div class="text-secondary">
                Mengen: {d.amounts.filter((x) => x.grams).map((x) => `${formatWeight(x.grams)} ${x.name}`).join(", ")}
              </div>
            {/if}
          {/if}
        </div>
      {/if}
    </div>
  {/each}
</div>

{#if !compact && items.length < total}
  <button class="btn btn-outline-secondary mt-3" disabled={loading} onclick={() => load(true)}>Weitere laden</button>
{/if}
