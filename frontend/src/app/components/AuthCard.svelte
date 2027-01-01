<script lang="ts">
  import type { Snippet } from "svelte";
  import Logo from "./Logo.svelte";
  let { title, children }: { title: string; children: Snippet } = $props();
</script>

<main class="container py-4 py-md-5" style="max-width: 27rem">
  <div class="text-center mb-4"><Logo size={56} /></div>
  <div class="card"><div class="card-body p-4">
    <h1 class="h5 mb-3">{title}</h1>
    {@render children()}
  </div></div>
</main>
