<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";

  interface Props {
    options: string[];
    value: string;
    onPick: (value: string) => void;
    freeTextLabel?: string;
    allowEmpty?: string;
    /** Bild (Data-URL) je Option, z. B. Piktogramm der Tierart */
    iconFor?: (option: string) => string | undefined;
  }
  let { options, value, onPick, freeTextLabel = "Andere Eingabe", allowEmpty, iconFor }: Props = $props();

  let free = $state("");

  $effect(() => {
    // Wert aus der Historie, der nicht in den Stammdaten steht → ins Freitextfeld
    if (value && !options.includes(value)) free = value;
  });

  const submitFree = (e: Event) => {
    e.preventDefault();
    if (free.trim()) onPick(free.trim());
  };
</script>

<div class="wl-choices mb-3">
  {#each options as opt (opt)}
    <button class="btn btn-lg {opt === value ? 'btn-success' : 'btn-outline-secondary'}" onclick={() => onPick(opt)}>
      {#if iconFor?.(opt)}<img class="pic" src={iconFor(opt)} alt="" />{/if}
      {opt}
    </button>
  {/each}
  {#if allowEmpty !== undefined}
    <button class="btn btn-lg {value === '' ? 'btn-success' : 'btn-outline-secondary'} fst-italic" onclick={() => onPick("")}>
      {allowEmpty}
    </button>
  {/if}
</div>

<form class="input-group" onsubmit={submitFree}>
  <span class="input-group-text"><MdIcon icon="edit" /></span>
  <input class="form-control form-control-lg" placeholder={freeTextLabel} bind:value={free} />
  <button class="btn btn-primary" type="submit" disabled={!free.trim()}>Übernehmen</button>
</form>

<style>
  .pic {
    height: 1.6em;
    width: 1.6em;
    object-fit: contain;
    margin-right: 0.35rem;
    vertical-align: middle;
  }
  :global([data-bs-theme="dark"]) .pic,
  .btn-success .pic {
    filter: invert(1);
  }
  .wl-choices {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr));
    gap: 0.5rem;
  }
</style>
