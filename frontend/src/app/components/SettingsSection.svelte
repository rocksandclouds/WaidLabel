<script lang="ts" module>
  const KEY = "waidlabel.settingsOpen";

  const readOpen = (): string[] => {
    try {
      const v = JSON.parse(localStorage.getItem(KEY) ?? "[]");
      return Array.isArray(v) ? v : [];
    } catch {
      return [];
    }
  };
</script>

<script lang="ts">
  /** Aufklappbarer Bereich der Einstellungen; das Gerät merkt sich, was offen ist */
  import type { Snippet } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";

  interface Props {
    id: string;
    title: string;
    children: Snippet;
  }
  let { id, title, children }: Props = $props();
  // svelte-ignore state_referenced_locally
  let open = $state(readOpen().includes(id));

  const remember = (e: Event & { currentTarget: HTMLDetailsElement }) => {
    open = e.currentTarget.open;
    try {
      const rest = readOpen().filter((k) => k !== id);
      localStorage.setItem(KEY, JSON.stringify(open ? [...rest, id] : rest));
    } catch {
      /* ignorieren */
    }
  };
</script>

<details class="card mb-3" {open} ontoggle={remember}>
  <summary class="card-header fw-semibold d-flex align-items-center justify-content-between gap-2 py-3" class:closed={!open}>
    {title}
    <MdIcon icon={open ? "expand_less" : "expand_more"} />
  </summary>
  <div class="card-body">{@render children()}</div>
</details>

<style>
  summary {
    cursor: pointer;
    list-style: none;
  }
  summary::-webkit-details-marker {
    display: none;
  }
  summary.closed {
    border-bottom: 0;
    border-radius: inherit;
  }
</style>
