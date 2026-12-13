<script lang="ts">
  import { onMount } from "svelte";

  const version = __WAIDLABEL_VERSION__;
  let serverVersion = $state<string | null>(null);

  onMount(async () => {
    try {
      serverVersion = (await (await fetch("/api/health")).json()).version ?? null;
    } catch {
      serverVersion = null;
    }
  });
</script>

<footer class="container-xl py-3 small text-secondary d-flex flex-wrap gap-2 justify-content-between">
  <span>
    WaidLabel v{version}
    {#if serverVersion && serverVersion !== version}
      · <span class="text-warning-emphasis">Server v{serverVersion} – Seite neu laden (Strg+F5)</span>
    {/if}
  </span>
  <a class="text-secondary" href="https://github.com/rocksandclouds/WaidLabel" target="_blank" rel="noreferrer">GitHub</a>
</footer>
