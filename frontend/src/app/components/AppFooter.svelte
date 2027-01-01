<script lang="ts">
  import { auth } from "../core/auth.svelte";

  const version = __WAIDLABEL_VERSION__;
  const serverVersion = $derived(auth.state?.version);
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
