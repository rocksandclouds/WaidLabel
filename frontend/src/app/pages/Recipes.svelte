<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import { formatWeight, parseWeight } from "../core/placeholders";
  import {
    expandRecipe, fatContent, formatPercent, ingredientsFromAmounts, normalizeRecipe, REFERENCE_GRAMS, roundGrams,
    totalForIngredient, totalGrams, type AmountRow,
  } from "../core/recipe";
  import type { MasterItem, RecipeRow } from "../core/types";

  /** Editorzeile: Zahlen als Text, damit Eingaben wie "2,5" erhalten bleiben */
  interface EditRow {
    name: string;
    grams: string;
    show_percent: boolean;
    label_group: string;
    fat_percent: string;
  }

  let loading = $state(true);
  let styles = $state<MasterItem[]>([]);
  let sorts = $state<MasterItem[]>([]);
  let selectedId = $state<number | null>(null);
  let editName = $state("");
  let editActive = $state(true);
  let editRows = $state<EditRow[]>([]);
  let savedSnapshot = $state("");
  let newName = $state("");

  // Rechner
  let calcSort = $state("");
  let calcMode = $state<"total" | "ingredient">("ingredient");
  let calcTotalText = $state("5 kg");
  let calcIndex = $state(0);
  let calcAmountText = $state("2 kg");

  const nf = (digits: number) => new Intl.NumberFormat("de-DE", { maximumFractionDigits: digits });

  /** Menge in g (Komma = Dezimaltrennzeichen, optional "g") oder mit "kg" ("2,5 kg") → ganze Gramm */
  const parseGrams = (input: string): number | null => {
    const m = /^(\d+(?:[.,]\d+)?)\s*(g|kg)?$/i.exec(input.trim());
    if (!m) return null;
    const v = parseFloat(m[1].replace(",", ".")) * (m[2]?.toLowerCase() === "kg" ? 1000 : 1);
    return roundGrams(v) || null;
  };
  const parsePercent = (input: string): number | null => {
    const m = /^(\d+(?:[.,]\d+)?)\s*%?$/.exec(input.trim());
    const v = m ? parseFloat(m[1].replace(",", ".")) : null;
    return v !== null && v <= 100 ? v : null;
  };
  const invalid = (input: string, parse: (s: string) => number | null) => input.trim() !== "" && parse(input) === null;

  const toEditRow = (r: RecipeRow): EditRow => ({
    name: r.name,
    grams: r.grams !== null ? String(roundGrams(r.grams)) : "",
    show_percent: r.show_percent !== false,
    label_group: r.label_group ?? "",
    fat_percent: r.fat_percent ? nf(1).format(r.fat_percent) : "",
  });

  const recipeRows = (): RecipeRow[] =>
    editRows
      .filter((r) => r.name.trim())
      .map((r) => ({
        name: r.name.trim(),
        grams: parseGrams(r.grams),
        show_percent: r.show_percent,
        label_group: r.label_group.trim() || null,
        fat_percent: parsePercent(r.fat_percent) || null,
      }));

  const selected = $derived(styles.find((s) => s.id === selectedId) ?? null);
  const snapshot = () => JSON.stringify([editName.trim(), editActive, recipeRows()]);
  const dirty = $derived(selected !== null && snapshot() !== savedSnapshot);
  const hasErrors = $derived(editRows.some((r) => invalid(r.grams, parseGrams) || invalid(r.fat_percent, parsePercent)));

  const sortName = $derived(calcSort || "Wildfleisch");
  /** Rezept je 1 kg mit eingesetzter Sorte – Grundlage für Summe, Vorschau und Rechner */
  const perKg = $derived(expandRecipe(recipeRows(), sortName));
  const sumPerKg = $derived(totalGrams(recipeRows() as AmountRow[]));
  const fatPerKg = $derived(fatContent(perKg));
  const groups = $derived(
    [...new Set(styles.flatMap((s) => (s.recipe ?? []).map((r) => r.label_group)).filter(Boolean))] as string[],
  );
  const amountRowsOptions = $derived(perKg.map((r, i) => ({ ...r, i })).filter((r) => r.grams && r.grams > 0));

  const calcTotal = $derived.by(() => {
    if (calcMode === "total") return parseWeight(calcTotalText);
    const g = parseWeight(calcAmountText);
    return g === null ? null : totalForIngredient(perKg, calcIndex, g);
  });
  const calcRows = $derived(calcTotal ? expandRecipe(recipeRows(), sortName, calcTotal) : []);
  const calcSum = $derived(totalGrams(calcRows));
  const calcFat = $derived(fatContent(calcRows));

  /** Eingegebene Mengen (z. B. wie tatsächlich gemacht) auf 1 kg Gesamtmasse umrechnen */
  const normalize = () => {
    if (hasErrors) {
      Toasts.error("Eingabe nicht erkannt – Menge in g oder kg (z. B. 250, 2,5 kg)");
      return;
    }
    const scaled = normalizeRecipe(editRows.map((r) => ({ ...r, grams: r.name.trim() ? parseGrams(r.grams) : null })));
    editRows = scaled.map((r, i) => ({ ...r, grams: r.grams !== null ? String(r.grams) : editRows[i].grams }));
  };

  const resetCalcIndex = () => {
    calcIndex = amountRowsOptions[0]?.i ?? 0;
  };

  const select = async (item: MasterItem) => {
    if (dirty && item.id !== selectedId) {
      const res = await appConfirm({ title: "Änderungen verwerfen?", message: `„${editName}“ wurde nicht gespeichert.`, buttons: ["yes", "no"] });
      if (res !== "yes") return;
    }
    selectedId = item.id;
    editName = item.name;
    editActive = item.active;
    editRows = (item.recipe ?? []).map(toEditRow);
    if (editRows.length === 0) editRows = [toEditRow({ name: "{sorte}", grams: null })];
    savedSnapshot = snapshot();
    resetCalcIndex();
  };

  const load = async () => {
    [styles, sorts] = await Promise.all([store.listMaster("sausage_style", true), store.listMaster("sausage_type")]);
    const current = styles.find((s) => s.id === selectedId) ?? styles[0];
    if (current) {
      selectedId = null; // erzwingt Neuladen ohne Rückfrage
      await select(current);
    } else {
      selectedId = null;
    }
  };

  const save = async () => {
    if (!selected || !editName.trim()) return;
    if (hasErrors) {
      Toasts.error("Eingabe nicht erkannt – Menge in g oder kg (z. B. 250, 2,5 kg), Fett in % (0–100)");
      return;
    }
    try {
      const recipe = recipeRows();
      const updated = await store.updateMaster("sausage_style", selected.id, {
        name: editName.trim(),
        active: editActive,
        group: selected.group,
        recipe: recipe.length ? recipe : null,
      });
      styles = styles.map((s) => (s.id === updated.id ? updated : s));
      editRows = (updated.recipe ?? []).map(toEditRow);
      savedSnapshot = snapshot();
      Toasts.message(`Rezept „${updated.name}“ gespeichert`);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const add = async (e: Event) => {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      const created = await store.createMaster("sausage_style", {
        name: newName.trim(),
        recipe: [{ name: "{sorte}", grams: null }],
      });
      newName = "";
      styles = [...styles, created];
      await select(created);
    } catch (err) {
      Toasts.error(err);
    }
  };

  const remove = async () => {
    if (!selected) return;
    const res = await appConfirm({
      title: `„${selected.name}“ löschen?`,
      message: "Tipp: „aktiv“ ausschalten blendet die Zubereitung im Wizard nur aus.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.deleteMaster("sausage_style", selected.id);
      styles = styles.filter((s) => s.id !== selected.id);
      selectedId = null;
      if (styles[0]) await select(styles[0]);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const move = async (idx: number, dir: -1 | 1) => {
    const j = idx + dir;
    if (j < 0 || j >= styles.length) return;
    [styles[idx], styles[j]] = [styles[j], styles[idx]];
    try {
      await store.reorderMaster("sausage_style", styles.map((s) => s.id));
    } catch (e) {
      Toasts.error(e);
    }
  };

  const moveRow = (idx: number, dir: -1 | 1) => {
    const j = idx + dir;
    if (j < 0 || j >= editRows.length) return;
    [editRows[idx], editRows[j]] = [editRows[j], editRows[idx]];
  };

  const restoreDefaults = async () => {
    const res = await appConfirm({
      title: "Rezepte: Standard wiederherstellen?",
      message: "Alle Zubereitungen werden durch die mitgelieferten Beispielrezepte ersetzt. Eigene Rezepte und Änderungen gehen verloren.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.restoreMaster("sausage_style");
      selectedId = null;
      await load();
      Toasts.message("Beispielrezepte wiederhergestellt");
    } catch (e) {
      Toasts.error(e);
    }
  };

  onMount(async () => {
    try {
      await load();
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });
</script>

<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
  <h2 class="h4 mb-0 me-auto"><MdIcon icon="menu_book" /> Rezepte</h2>
  {#if auth.isAdmin}<button class="btn btn-outline-secondary" onclick={restoreDefaults}><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>{/if}
</div>

{#if loading}
  <div class="spinner-border"></div>
{:else}
  <div class="row g-3">
    <div class="col-lg-3">
      {#if auth.isAdmin}
      <form class="input-group input-group-sm mb-2" onsubmit={add}>
        <input class="form-control" placeholder="Neue Zubereitung" bind:value={newName} aria-label="Neue Zubereitung" />
        <button class="btn btn-success" disabled={!newName.trim()} title="hinzufügen"><MdIcon icon="add" /></button>
      </form>
      {/if}
      <div class="list-group">
        {#each styles as item, idx (item.id)}
          <div class="list-group-item list-group-item-action d-flex align-items-center gap-1 p-0 {item.id === selectedId ? 'active' : ''} {item.active ? '' : 'opacity-50'}">
            <button class="btn btn-link text-start text-decoration-none flex-grow-1 py-2 px-3 wl-pick" onclick={() => select(item)}>
              {item.name}
            </button>
            {#if auth.isAdmin}
            <div class="btn-group btn-group-sm me-1 wl-move">
              <button class="btn btn-sm" onclick={() => move(idx, -1)} title="nach oben"><MdIcon icon="arrow_upward" /></button>
              <button class="btn btn-sm" onclick={() => move(idx, 1)} title="nach unten"><MdIcon icon="arrow_downward" /></button>
            </div>
            {/if}
          </div>
        {:else}
          <div class="list-group-item text-secondary">Keine Rezepte</div>
        {/each}
      </div>
    </div>

    <div class="col-lg-9">
      {#if selected}
        <div class="card mb-3">
          <!-- Rezepte gelten für alle: ohne Verwaltungsrechte nur ansehen -->
          <fieldset class="card-body" disabled={!auth.isAdmin}>
            <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
              <input class="form-control form-control-lg" style="flex: 1 1 14rem" bind:value={editName} aria-label="Name" />
              <div class="form-check form-switch mb-0" title="im Bratwurst-Wizard anbieten">
                <input class="form-check-input" type="checkbox" id="style-active" bind:checked={editActive} />
                <label class="form-check-label" for="style-active">aktiv</label>
              </div>
              {#if auth.isAdmin}
              <button class="btn btn-outline-danger" onclick={remove} title="löschen"><MdIcon icon="delete" /></button>
              <button class="btn btn-success" disabled={!dirty || !editName.trim()} onclick={save}><MdIcon icon="save" /> Speichern</button>
              {/if}
            </div>

            <div class="table-responsive">
              <table class="table table-sm align-middle mb-2">
                <thead>
                  <tr class="small text-secondary">
                    <th>Zutat</th>
                    <th style="width: 7.5rem" title="Gramm je kg – oder Mengen wie gemacht eingeben und auf 1 kg normieren">g je kg</th>
                    <th class="text-center" style="width: 3rem" title="Anteil (%) auf dem Label angeben">%</th>
                    <th style="width: 9rem" title="auf dem Label unter diesem Namen zusammenfassen">Label-Gruppe</th>
                    <th style="width: 6.5rem" title="Fettanteil für die Fettberechnung (z. B. Speck)">Fett %</th>
                    <th style="width: 7rem"></th>
                  </tr>
                </thead>
                <tbody>
                  {#each editRows as row, idx (idx)}
                    <tr>
                      <td><input class="form-control form-control-sm" bind:value={row.name} placeholder="Zutat" aria-label="Zutat" /></td>
                      <td>
                        <input class="form-control form-control-sm {invalid(row.grams, parseGrams) ? 'is-invalid' : ''}" inputmode="decimal"
                          bind:value={row.grams} placeholder="ohne" aria-label="g je kg" />
                      </td>
                      <td class="text-center">
                        <input class="form-check-input" type="checkbox" bind:checked={row.show_percent} aria-label="% drucken" />
                      </td>
                      <td>
                        <input class="form-control form-control-sm" list="label-groups" bind:value={row.label_group} placeholder="–" aria-label="Label-Gruppe" />
                      </td>
                      <td>
                        <input class="form-control form-control-sm {invalid(row.fat_percent, parsePercent) ? 'is-invalid' : ''}" inputmode="decimal"
                          bind:value={row.fat_percent} placeholder="–" aria-label="Fett %" />
                      </td>
                      <td class="text-end text-nowrap">
                        <div class="btn-group btn-group-sm">
                          <button class="btn btn-outline-secondary" onclick={() => moveRow(idx, -1)} title="nach oben"><MdIcon icon="arrow_upward" /></button>
                          <button class="btn btn-outline-secondary" onclick={() => moveRow(idx, 1)} title="nach unten"><MdIcon icon="arrow_downward" /></button>
                          <button class="btn btn-outline-danger" onclick={() => editRows.splice(idx, 1)} title="entfernen"><MdIcon icon="delete" /></button>
                        </div>
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
              <datalist id="label-groups">{#each groups as g (g)}<option value={g}></option>{/each}</datalist>
            </div>

            <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
              <button class="btn btn-sm btn-outline-secondary"
                onclick={() => editRows.push({ name: "", grams: "", show_percent: true, label_group: "", fat_percent: "" })}>
                <MdIcon icon="add" /> Zutat
              </button>
              <span class="ms-auto small {Math.abs(sumPerKg - REFERENCE_GRAMS) > 50 && sumPerKg > 0 ? 'text-warning-emphasis' : 'text-secondary'}">
                Summe: {nf(0).format(sumPerKg)} g von 1 kg
                {#if fatPerKg}· Fett ca. {formatPercent(fatPerKg.share)}{/if}
              </span>
              <button class="btn btn-sm btn-outline-primary" disabled={sumPerKg <= 0 || sumPerKg === REFERENCE_GRAMS} onclick={normalize}
                title="Mengen so umrechnen, dass die Summe 1 kg ergibt">
                <MdIcon icon="balance" /> Auf 1 kg normieren
              </button>
            </div>
            <div class="small text-secondary">
              <code>{"{sorte}"}</code> = Wurstsorte (bei „Reh/Wildschwein“ hälftig). Leere Menge = ohne Mengenangabe.
              Rezept wie gemacht eingeben (z. B. „3 kg“ Reh, „45“ g Salz) und dann auf 1 kg normieren.
              Ohne Haken bei % erscheint nur der Name; Zutaten derselben Label-Gruppe werden auf dem Label zusammengefasst.
            </div>
            <div class="mt-2 p-2 rounded bg-body-tertiary">
              <div class="small text-secondary">Zutatenliste auf dem Label ({sortName}):</div>
              {ingredientsFromAmounts(perKg) || "–"}
            </div>
          </fieldset>
        </div>

        <div class="card">
          <div class="card-body">
            <h3 class="h5"><MdIcon icon="calculate" /> Rechner</h3>
            <div class="row g-2 align-items-end mb-3">
              <div class="col-sm-4">
                <label class="form-label small" for="calc-sort">Sorte (optional)</label>
                <select id="calc-sort" class="form-select" bind:value={calcSort} onchange={resetCalcIndex}>
                  <option value="">–</option>
                  {#each sorts as s (s.id)}<option value={s.name}>{s.name}</option>{/each}
                </select>
              </div>
              <div class="col-sm-8">
                <div class="btn-group btn-group-sm mb-1" role="group">
                  <input type="radio" class="btn-check" id="mode-ing" value="ingredient" bind:group={calcMode} />
                  <label class="btn btn-outline-secondary" for="mode-ing">Ich habe …</label>
                  <input type="radio" class="btn-check" id="mode-total" value="total" bind:group={calcMode} />
                  <label class="btn btn-outline-secondary" for="mode-total">Gesamtmenge</label>
                </div>
                {#if calcMode === "ingredient"}
                  <div class="input-group">
                    <select class="form-select" bind:value={calcIndex} aria-label="Zutat">
                      {#each amountRowsOptions as r (r.i)}<option value={r.i}>{r.name}</option>{/each}
                    </select>
                    <input class="form-control {calcAmountText.trim() && parseWeight(calcAmountText) === null ? 'is-invalid' : ''}"
                      style="max-width: 9rem" inputmode="decimal" bind:value={calcAmountText} placeholder="z. B. 2 kg" aria-label="Menge" />
                  </div>
                {:else}
                  <input class="form-control {calcTotalText.trim() && parseWeight(calcTotalText) === null ? 'is-invalid' : ''}"
                    inputmode="decimal" bind:value={calcTotalText} placeholder="z. B. 5 kg" aria-label="Gesamtmenge" />
                {/if}
              </div>
            </div>
            {#if calcRows.length}
              <div class="table-responsive">
                <table class="table table-sm mb-2">
                  <tbody>
                    {#each calcRows as r, i (i)}
                      <tr class={calcMode === "ingredient" && i === calcIndex ? "fw-semibold" : ""}>
                        <td>{r.name}{#if r.label_group}<span class="badge text-bg-secondary ms-1">{r.label_group}</span>{/if}</td>
                        <td class="text-end text-nowrap">{r.grams !== null ? formatWeight(r.grams) : "–"}</td>
                        <td class="text-end text-secondary small" style="width: 5rem">{r.grams && calcSum ? formatPercent(r.grams / calcSum) : ""}</td>
                      </tr>
                    {/each}
                  </tbody>
                  <tfoot>
                    <tr class="fw-semibold">
                      <td>Gesamt{#if calcFat}<span class="fw-normal small text-secondary ms-2">Fett ca. {formatPercent(calcFat.share)} ({formatWeight(Math.round(calcFat.grams))})</span>{/if}</td>
                      <td class="text-end text-nowrap">{formatWeight(calcSum)}</td>
                      <td></td>
                    </tr>
                  </tfoot>
                </table>
              </div>
            {:else}
              <p class="text-secondary mb-0">Menge eingeben – das Rezept wird hochgerechnet.</p>
            {/if}
          </div>
        </div>
      {:else}
        <p class="text-secondary">Links eine Zubereitung wählen{auth.isAdmin ? " oder neu anlegen" : ""}.</p>
      {/if}
    </div>
  </div>
{/if}

<style>
  .wl-pick {
    color: inherit;
  }
  .list-group-item.active .wl-move .btn {
    color: inherit;
  }
</style>
