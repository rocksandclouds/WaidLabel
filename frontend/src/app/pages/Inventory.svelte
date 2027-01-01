<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import Scanner from "../components/Scanner.svelte";
  import { store } from "../core/datastore";
  import { formatDate, formatWeight } from "../core/placeholders";
  import { beep } from "../core/scanner";
  import { canTake, packWeight, placementText, placeName } from "../core/stock";
  import type { InventoryResult, StockItem, StorageLocation } from "../core/types";

  /** Zählstand übersteht Neuladen oder Bildschirmsperre */
  const KEY = "waidlabel.inventory";

  let locations = $state<StorageLocation[]>([]);
  let items = $state<StockItem[]>([]);
  let locationId = $state<number | null>(null);
  let counts = $state<Record<string, number>>({});
  let last = $state<{ ok: boolean; text: string } | null>(null);
  let result = $state<InventoryResult | null>(null);
  let loading = $state(true);
  let saving = $state(false);

  const countable = $derived(locations.filter((l) => l.id > 0 && !l.external && canTake(l.id, locations)));
  const place = $derived(countable.find((l) => l.id === locationId));
  const title = $derived(place ? placeName(place.id, locations) : "");
  const bookedAt = (i: StockItem) => i.placements.find((p) => p.location_id === locationId)?.quantity ?? 0;
  const byTitle = (a: StockItem, b: StockItem) => a.title.localeCompare(b.title, "de") || a.produced_on.localeCompare(b.produced_on);
  const expected = $derived(items.filter((i) => bookedAt(i) > 0).sort(byTitle));
  const missing = $derived(expected.filter((i) => (counts[i.code] ?? 0) < bookedAt(i)));
  const complete = $derived(expected.filter((i) => (counts[i.code] ?? 0) >= bookedAt(i)));
  /** gezählt, aber hier nicht gebucht */
  const foreign = $derived(items.filter((i) => bookedAt(i) === 0 && counts[i.code] > 0).sort(byTitle));
  const total = $derived(expected.reduce((n, i) => n + bookedAt(i), 0));
  const found = $derived(expected.reduce((n, i) => n + Math.min(counts[i.code] ?? 0, bookedAt(i)), 0));
  const started = $derived(Object.values(counts).some((n) => n > 0));

  const load = async () => {
    [locations, items] = await Promise.all([store.listLocations(), store.listStock({ includeEmpty: true })]);
  };

  onMount(async () => {
    try {
      await load();
      const saved = JSON.parse(localStorage.getItem(KEY) ?? "null") as { location: number; counts: Record<string, number> } | null;
      if (saved && countable.some((l) => l.id === saved.location)) {
        locationId = saved.location;
        // inzwischen gelöschte Packungen nicht mitzählen
        counts = Object.fromEntries(Object.entries(saved.counts).filter(([code]) => items.some((i) => i.code === code)));
      }
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });

  const persist = () => {
    try {
      if (locationId === null) localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, JSON.stringify({ location: locationId, counts }));
    } catch {
      /* ohne Zwischenspeicher weiter */
    }
  };

  const begin = (id: number) => {
    locationId = id;
    counts = {};
    last = null;
    result = null;
    persist();
  };

  const setCount = (i: StockItem, n: number) => {
    counts[i.code] = Math.max(0, i.kind === "meat" ? Math.min(1, n) : Math.round(n || 0));
    persist();
  };

  const say = (ok: boolean, text: string) => {
    beep(ok);
    last = { ok, text };
  };

  const onCode = (code: string) => {
    const i = items.find((x) => x.code === code);
    if (!i) return say(false, `Code ${code} ist nicht bekannt oder liegt in einem Lager, das nicht für dich freigegeben ist`);
    // Fleisch liegt genau einmal irgendwo: aus einem nur einsehbaren Lager lässt es sich nicht hierher buchen
    if (i.kind === "meat" && (i.elsewhere || i.placements.some((p) => !canTake(p.location_id, locations))))
      return say(false, `${i.title} gehört laut Bestand nicht hierher (${placementText(i, locations)})`);
    const n = counts[code] ?? 0;
    if (i.kind === "meat" && n) return say(false, `${i.title} ist schon gezählt`);
    setCount(i, n + 1);
    const booked = bookedAt(i);
    if (!booked) return say(false, `${i.title} gehört laut Bestand nicht hierher (${placementText(i, locations)})`);
    say(true, booked > 1 || n ? `${i.title}: ${n + 1} von ${booked}` : i.title);
  };

  const cancel = async () => {
    if (started) {
      const res = await appConfirm({ title: "Inventur verwerfen?", message: "Die gezählten Packungen gehen verloren, am Bestand ändert sich nichts.", buttons: ["yes", "no"] });
      if (res !== "yes") return;
    }
    locationId = null;
    counts = {};
    persist();
  };

  const finish = async () => {
    if (locationId === null || saving) return;
    const lost = total - found;
    const res = await appConfirm({
      title: "Bestand übernehmen?",
      message: lost
        ? `${lost} nicht gezählte Packung${lost === 1 ? " wird" : "en werden"} aus „${title}“ ausgebucht. Einzelne lassen sich danach auf der Seite der Packung zurückholen.`
        : `Der Bestand in „${title}“ wird auf die gezählten Mengen gesetzt.`,
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    saving = true;
    try {
      result = await store.saveInventory(locationId, $state.snapshot(counts));
      locationId = null;
      counts = {};
      persist();
      await load();
      window.scrollTo({ top: 0 });
    } catch (e) {
      Toasts.error(e);
    } finally {
      saving = false;
    }
  };
</script>

<h2 class="h4 mb-3"><MdIcon icon="fact_check" /> Inventur{place ? `: ${title}` : ""}</h2>

{#if loading}
  <div class="spinner-border"></div>
{:else if !place}
  {#if result}
    <div class="alert alert-success">
      <MdIcon icon="check_circle" />
      {#if result.missing || result.moved || result.added}
        Bestand angepasst: {[
          result.missing ? `${result.missing} ausgebucht` : "",
          result.moved ? `${result.moved} hierher umgebucht` : "",
          result.added ? `${result.added} zusätzlich gefunden` : "",
        ].filter(Boolean).join(", ")}.
      {:else}Alles stimmt, der Bestand bleibt unverändert.{/if}
    </div>
  {/if}
  <p class="text-secondary">Welcher Lagerort soll gezählt werden?</p>
  <div class="list-group">
    {#each countable.filter((l) => l.active) as l (l.id)}
      {@const n = items.reduce((sum, i) => sum + (i.placements.find((p) => p.location_id === l.id)?.quantity ?? 0), 0)}
      <button class="list-group-item list-group-item-action d-flex" onclick={() => begin(l.id)}>
        <span class="me-auto fw-semibold">{placeName(l.id, locations)}</span><span class="text-secondary">{n} Packung{n === 1 ? "" : "en"}</span>
      </button>
    {/each}
  </div>
{:else}
  <Scanner {onCode} paused={saving} />

  {#if last}
    <div class="alert {last.ok ? 'alert-success' : 'alert-warning'} py-2" role="status">
      <MdIcon icon={last.ok ? "check_circle" : "warning"} /> {last.text}
    </div>
  {/if}

  <div class="fw-semibold mb-1">{found} von {total} gefunden</div>
  <div class="progress mb-3" style="height: 0.6rem"><div class="progress-bar" style:width="{total ? (found / total) * 100 : 0}%"></div></div>

  {#each [["Fehlt noch", missing], ["Hier nicht gebucht", foreign], ["Vollständig", complete]] as [string, StockItem[]][] as [title, list] (title)}
    {#if list.length}
      <h3 class="h6">{title} ({list.length})</h3>
      <div class="list-group mb-3">
        {#each list as i (i.code)}
          <div class="list-group-item d-flex align-items-center gap-2">
            <div class="me-auto" style="min-width: 0">
              <div>{i.title}</div>
              <div class="small text-secondary">{[packWeight(i, formatWeight), formatDate(i.produced_on), i.code].filter(Boolean).join(" · ")}</div>
            </div>
            {#if i.kind === "meat"}
              <input class="form-check-input fs-4 m-0 flex-shrink-0" type="checkbox" aria-label="vorhanden: {i.title}" checked={!!counts[i.code]} onchange={(e) => setCount(i, e.currentTarget.checked ? 1 : 0)} />
            {:else}
              <div class="d-flex align-items-center gap-1 flex-shrink-0">
                <input class="form-control text-center" style="width: 4.5rem" type="number" min="0" aria-label="gezählt: {i.title}" value={counts[i.code] ?? 0} onchange={(e) => setCount(i, e.currentTarget.valueAsNumber)} />
                {#if bookedAt(i)}<span class="text-secondary text-nowrap">/ {bookedAt(i)}</span>{/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  {/each}

  <div class="d-flex gap-2">
    <button class="btn btn-success btn-lg" disabled={saving} onclick={finish}><MdIcon icon="done_all" /> Abschließen</button>
    <button class="btn btn-outline-secondary btn-lg" disabled={saving} onclick={cancel}>Abbrechen</button>
  </div>
{/if}
