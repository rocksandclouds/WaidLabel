<script lang="ts">
  import type { ExportedLabelTemplate } from "$/types";
  import { renderLabel } from "../core/render";

  interface Props {
    template: ExportedLabelTemplate | null;
    variables: Record<string, string>;
    maxHeight?: string;
  }
  let { template, variables, maxHeight = "10rem" }: Props = $props();

  let src = $state<string>("");
  let error = $state<string>("");
  let seq = 0;

  $effect(() => {
    const tpl = template;
    const vars = $state.snapshot(variables);
    if (!tpl) return;
    const mySeq = ++seq;
    const timer = setTimeout(() => {
      renderLabel(tpl, vars)
        .then((url) => {
          if (mySeq === seq) {
            src = url;
            error = "";
          }
        })
        .catch((e) => (error = String(e)));
    }, 120);
    return () => clearTimeout(timer);
  });
</script>

{#if error}
  <div class="text-danger small">{error}</div>
{:else if src}
  <img class="wl-label" {src} alt="Label-Vorschau" style:max-height={maxHeight} />
{:else}
  <div class="placeholder-glow"><span class="placeholder col-12" style:height={maxHeight}></span></div>
{/if}

<style>
  .wl-label {
    max-width: 100%;
    background: #fff;
    border-radius: 4px;
    box-shadow: 0 0 0 1px #bbb, 0 2px 6px rgba(0, 0, 0, 0.15);
  }
</style>
