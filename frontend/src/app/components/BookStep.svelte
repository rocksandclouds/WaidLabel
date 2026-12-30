<script lang="ts" module>
  /** Codes eines Drucks; bleibt im Wizard erhalten, damit Zurückblättern nicht doppelt bucht */
  export interface BookSession {
    signature: string;
    codes: string[];
    booked: boolean;
  }
</script>

<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import type { PrintPage } from "$/types";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { countLabels } from "../core/placeholders";
  import { lastLocation, splitPlacements, withCodes } from "../core/stock";
  import type { PrintJob, PrintJobInput, StockItem, StockItemInput, StockKind, StorageLocation, TemplateFull } from "../core/types";
  import LocationSelect from "./LocationSelect.svelte";
  import PrintStep from "./PrintStep.svelte";
  import SplitInput from "./SplitInput.svelte";

  interface Props {
    kind: StockKind;
    template: TemplateFull;
    pages: PrintPage[];
    buildJob: (codes: string[]) => PrintJobInput;
    /** Fleisch: ein Eintrag je Packung, Wurst: genau einer */
    makeItems: (codes: string[]) => Omit<StockItemInput, "placements">[];
    /** schon eingebuchtes gleiches Produkt (Wurst) */
    findExisting?: () => Promise<StockItem | null>;
    onSaved?: (job: PrintJob) => void;
    session: BookSession | null;
  }
  let { kind, template, pages, buildJob, makeItems, findExisting, onSaved, session = $bindable() }: Props = $props();

  let locations = $state<StorageLocation[]>([]);
  let existing = $state<StockItem | null>(null);
  let error = $state("");
  /** Fleisch: Ort je Packung */
  let targets = $state<(number | null)[]>([]);
  /** Wurst: Menge je Ort */
  let split = $state<Record<number, number | null>>({});

  const total = $derived(countLabels(pages));
  const printPages = $derived(session ? withCodes(pages, session.codes, kind) : pages);
  const placements = $derived(splitPlacements(total, split));
  const blocked = $derived(
    error || (!session ? "Codes werden geladen …" : kind === "sausage" && !session.booked && !placements ? "Es sind mehr Packungen verteilt als gedruckt werden." : ""),
  );
  const allSame = $derived(targets.every((t) => t === targets[0]) ? (targets[0] ?? null) : null);

  const start = async () => {
    error = "";
    try {
      const signature = JSON.stringify([makeItems([]), total]);
      if (session?.signature !== signature) {
        session = null;
        existing = (await findExisting?.()) ?? null;
        const codes = existing ? [existing.code] : await store.newCodes(kind === "meat" ? total : 1);
        session = { signature, codes, booked: false };
      }
      const last = lastLocation.get(kind);
      const home = locations.some((l) => l.id === last && l.active) ? last : null;
      targets = Array.from({ length: total }, () => home);
      split = home ? { [home]: total } : {};
    } catch (e) {
      error = `Lager nicht erreichbar: ${e}`;
    }
  };

  onMount(async () => {
    try {
      locations = await store.listLocations();
    } catch (e) {
      Toasts.error(e);
    }
    await start();
  });

  const save = async (): Promise<PrintJob | null> => {
    if (!session) return null;
    const job = buildJob($state.snapshot(session.codes));
    // erneuter Druck derselben Packungen: nur Historie
    if (session.booked) return store.addHistory(job);
    const items = makeItems(session.codes).map((item, i) => ({
      ...item,
      placements: kind === "meat" ? [{ location_id: targets[i] ?? null, quantity: 1 }] : (placements ?? []),
    }));
    const res = await store.bookStock(items, job);
    session.booked = true;
    if (kind === "meat") lastLocation.set(kind, targets[0] ?? null);
    else {
      const own = items[0].placements.find((p) => locations.some((l) => l.id === p.location_id && !l.external));
      lastLocation.set(kind, own?.location_id ?? null);
    }
    return res.job;
  };

  /** neuer Durchgang: Druckschritt samt „gespeichert“ zurücksetzen */
  let run = $state(0);
  const bookAgain = () => {
    session = null;
    run++;
    return start();
  };
</script>

{#key run}
<PrintStep {template} pages={printPages} {save} {onSaved} {blocked} pageExtra={kind === "meat" ? packTarget : undefined}>
  {#if session?.booked}
    <div class="alert alert-info d-flex flex-wrap gap-2 align-items-center">
      <span class="me-auto"><MdIcon icon="inventory_2" /> Eingebucht. Ein weiterer Druck ersetzt nur Etiketten und bucht nichts dazu.</span>
      <a class="btn btn-sm btn-outline-secondary" href="#/lager">Zum Lager</a>
      <button class="btn btn-sm btn-outline-secondary" onclick={bookAgain}>Weitere Packungen buchen</button>
    </div>
  {:else if session}
    <div class="card mb-3">
      <div class="card-body">
        <h3 class="h6"><MdIcon icon="inventory_2" /> Einlagern beim Drucken oder Speichern</h3>
        {#if existing}
          <div class="alert alert-info py-2">
            Dieses Produkt gibt es in der Charge schon (Code {existing.code}). Die {total} Packungen kommen dazu.
          </div>
        {/if}
        {#if kind === "meat"}
          <div style="max-width: 22rem">
            <LocationSelect {locations} value={allSame} label="Lagerort für alle" onPick={(id) => (targets = targets.map(() => id))} />
          </div>
          {#if total > 1}<div class="form-text">Gilt für alle {total} Packungen. Einzelne lassen sich unter der Vorschau ändern.</div>{/if}
        {:else}
          <SplitInput {locations} {total} bind:split />
        {/if}
      </div>
    </div>
  {/if}
</PrintStep>
{/key}

{#snippet packTarget(idx: number)}
  {#if !session?.booked && total > 1}
    <div class="mt-1"><LocationSelect small {locations} value={targets[idx] ?? null} label="Lagerort Packung {idx + 1}" onPick={(id) => (targets[idx] = id)} /></div>
  {/if}
{/snippet}
