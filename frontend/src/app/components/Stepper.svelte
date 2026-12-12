<script lang="ts">
  interface Props {
    steps: string[];
    current: number;
    /** höchster bereits erreichbarer Schritt */
    reachable: number;
    onSelect: (idx: number) => void;
  }
  let { steps, current, reachable, onSelect }: Props = $props();
</script>

<ol class="wl-stepper mb-3">
  {#each steps as label, idx (idx)}
    <li class:active={idx === current} class:done={idx < current}>
      <button class="btn btn-link p-0" disabled={idx > reachable} onclick={() => onSelect(idx)}>
        <span class="num">{idx + 1}</span>
        <span class="lbl">{label}</span>
      </button>
    </li>
  {/each}
</ol>

<style>
  .wl-stepper {
    display: flex;
    gap: 0.25rem;
    list-style: none;
    padding: 0;
    margin: 0;
    overflow-x: auto;
  }
  .wl-stepper li {
    flex: 1 1 0;
    min-width: 0;
    border-bottom: 3px solid var(--bs-border-color);
    padding-bottom: 0.25rem;
  }
  .wl-stepper li.done {
    border-color: var(--wl-accent-soft);
  }
  .wl-stepper li.active {
    border-color: var(--wl-accent);
  }
  .wl-stepper button {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    text-decoration: none;
    color: var(--bs-body-color);
    width: 100%;
    min-width: 0;
  }
  .wl-stepper button:disabled {
    opacity: 0.45;
  }
  .num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.6rem;
    height: 1.6rem;
    flex: none;
    border-radius: 50%;
    background: var(--bs-secondary-bg);
    font-weight: 600;
    font-size: 0.85rem;
  }
  .active .num {
    background: var(--wl-accent);
    color: #fff;
  }
  .lbl {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 0.9rem;
  }
  @media (max-width: 576px) {
    .wl-stepper li:not(.active) .lbl {
      display: none;
    }
  }
</style>
