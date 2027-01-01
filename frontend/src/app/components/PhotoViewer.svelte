<script lang="ts">
  /** Fotos bildschirmfüllend: blättern (Knöpfe, Pfeiltasten, Wischen), auf privat stellen, löschen */
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { store } from "../core/datastore";
  import type { Photo } from "../core/types";

  interface Props {
    photos: Photo[];
    index: number;
    title: string;
    /** fehlt = darf nicht löschen */
    onDelete?: (photo: Photo) => void;
    /** fehlt = darf Privates nicht festlegen */
    onPrivate?: (photo: Photo) => void;
    onClose: () => void;
  }
  let { photos, index = $bindable(), title, onDelete, onPrivate, onClose }: Props = $props();

  const photo = $derived(photos[Math.min(index, photos.length - 1)]);
  let startX = 0;

  const step = (d: number) => (index = (Math.min(index, photos.length - 1) + d + photos.length) % photos.length);
  const key = (e: KeyboardEvent) => {
    // Rückfrage beim Löschen liegt darüber und hat Vorrang
    if (document.querySelector(".modal.show")) return;
    if (e.key === "Escape") onClose();
    else if (e.key === "ArrowLeft") step(-1);
    else if (e.key === "ArrowRight") step(1);
  };
  const swipe = (e: TouchEvent) => {
    const dx = e.changedTouches[0].clientX - startX;
    if (Math.abs(dx) > 50 && photos.length > 1) step(dx < 0 ? 1 : -1);
  };
  const focus = (el: HTMLElement) => el.focus();
</script>

<svelte:window onkeydown={key} />

{#if photo}
  <div class="viewer" role="dialog" aria-modal="true" aria-label="Erlegerfoto: {title}" ontouchstart={(e) => (startX = e.touches[0].clientX)} ontouchend={swipe} tabindex="-1" use:focus>
    <div class="d-flex align-items-center gap-2 p-2">
      <span class="me-auto ps-2 text-truncate">{title}{photos.length > 1 ? ` (${Math.min(index, photos.length - 1) + 1}/${photos.length})` : ""}</span>
      {#if onPrivate}
        <button class="btn {photo.private ? 'btn-light' : 'btn-outline-light'} text-nowrap" aria-pressed={photo.private} title={photo.private ? "Nur du siehst dieses Foto" : "Alle sehen dieses Foto"} onclick={() => onPrivate(photo)}>
          <MdIcon icon={photo.private ? "lock" : "lock_open"} /> Privat
        </button>
      {/if}
      {#if onDelete}<button class="btn btn-outline-light" title="Foto löschen" aria-label="Foto löschen" onclick={() => onDelete(photo)}><MdIcon icon="delete" /></button>{/if}
      <button class="btn btn-outline-light" title="Schließen" aria-label="Schließen" onclick={onClose}><MdIcon icon="close" /></button>
    </div>
    <div class="stage">
      <img src={store.photoUrl(photo)} alt="Erlegerfoto {title}" />
      {#if photos.length > 1}
        <button class="btn btn-dark nav-prev" aria-label="Vorheriges Foto" onclick={() => step(-1)}><MdIcon icon="chevron_left" /></button>
        <button class="btn btn-dark nav-next" aria-label="Nächstes Foto" onclick={() => step(1)}><MdIcon icon="chevron_right" /></button>
      {/if}
    </div>
  </div>
{/if}

<style>
  /* unter den Bootstrap-Dialogen (1055), damit die Rückfrage beim Löschen darüber liegt */
  .viewer {
    position: fixed;
    inset: 0;
    z-index: 1045;
    display: flex;
    flex-direction: column;
    background: rgba(0, 0, 0, 0.94);
    color: #fff;
    outline: none;
  }
  .stage {
    position: relative;
    flex: 1;
    min-height: 0;
  }
  .stage img {
    width: 100%;
    height: 100%;
    object-fit: contain;
  }
  .nav-prev,
  .nav-next {
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    opacity: 0.8;
  }
  .nav-prev {
    left: 0.5rem;
  }
  .nav-next {
    right: 0.5rem;
  }
</style>
