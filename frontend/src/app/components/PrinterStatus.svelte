<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { connectedPrinterName, connectionState, printerClient, rfidInfo } from "$/stores/app";

  interface Props {
    /** compact = eine Zeile für die Navigation, sonst Karte */
    compact?: boolean;
  }
  let { compact = false }: Props = $props();

  const connected = $derived($connectionState === "connected");
  const tag = $derived($rfidInfo.labelRfidInfo?.tagPresent ? $rfidInfo.labelRfidInfo : undefined);
  const paper = $derived($rfidInfo.paperInfo);
  const usage = $derived(tag && tag.allPaper > 0 ? { used: tag.usedPaper, all: tag.allPaper } : undefined);
  const percent = $derived(usage ? Math.min(100, Math.round((usage.used / usage.all) * 100)) : 0);
  const format = $derived(
    paper?.paperWidth && paper?.paperHeight ? `${Math.round(paper.paperWidth)} × ${Math.round(paper.paperHeight)} mm` : undefined,
  );

  const refresh = () => $printerClient?.fetchRfidInfo().catch(() => undefined);
</script>

{#if connected}
  {#if compact}
    {#if usage || format}
      <span class="wl-paper small text-secondary text-nowrap" title="Etiketten verbraucht / gesamt · Papierformat">
        <MdIcon icon="receipt_long" />
        {#if usage}{usage.used}/{usage.all}{/if}{#if usage && format}&nbsp;·&nbsp;{/if}{#if format}{format}{/if}
      </span>
    {/if}
  {:else}
    <div class="card mb-4">
      <div class="card-body d-flex flex-wrap align-items-center gap-3">
        <MdIcon icon="print" class="fs-3 text-success" />
        <div class="me-auto">
          <div class="fw-semibold">{$connectedPrinterName || "Drucker"} verbunden</div>
          <div class="small text-secondary">
            {#if format}Papier: {format}{:else}Papierformat nicht ausgelesen{/if}
          </div>
        </div>
        {#if usage}
          <div style="min-width: 12rem">
            <div class="d-flex justify-content-between small">
              <span>Etiketten</span><span class="fw-semibold">{usage.used}/{usage.all}</span>
            </div>
            <div class="progress" style="height: 0.5rem" role="progressbar" aria-valuenow={percent} aria-valuemin="0" aria-valuemax="100">
              <div class="progress-bar" style:width="{percent}%"></div>
            </div>
            <div class="small text-secondary">noch {usage.all - usage.used} übrig</div>
          </div>
        {:else}
          <div class="small text-secondary">Rolle ohne RFID – kein Verbrauch verfügbar</div>
        {/if}
        <button class="btn btn-sm btn-outline-secondary" title="Papierdaten neu lesen" onclick={refresh}>
          <MdIcon icon="refresh" />
        </button>
      </div>
    </div>
  {/if}
{/if}
