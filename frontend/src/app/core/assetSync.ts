import { get, type Writable } from "svelte/store";
import { userFonts, userIcons } from "$/stores/app";
import { Toasts } from "$/utils/toasts";
import { store } from "./datastore";

/**
 * niimblue speichert eigene Schriften/Icons im localStorage. WaidLabel gleicht sie mit dem
 * Server ab, damit sie auf allen Geräten verfügbar sind (Server gewinnt; Gerätedaten werden
 * nur hochgeladen, wenn der Server noch nichts hat).
 */
const syncOne = async <T>(kind: "fonts" | "icons", st: Writable<T[]>) => {
  const remote = await store.getAssets<T>(kind);
  const local = get(st);
  let lastJson: string;

  if (remote.length > 0) {
    st.set(remote);
    lastJson = JSON.stringify(remote);
  } else {
    if (local.length > 0) await store.saveAssets(kind, local);
    lastJson = JSON.stringify(local);
  }

  st.subscribe((value) => {
    const json = JSON.stringify(value);
    if (json === lastJson) return;
    lastJson = json;
    store.saveAssets(kind, value).catch((e) => Toasts.error(`Speichern (${kind}) fehlgeschlagen: ${e}`));
  });
};

export const syncAssets = async () => {
  try {
    await Promise.all([syncOne("fonts", userFonts), syncOne("icons", userIcons)]);
  } catch (e) {
    Toasts.error(`Schriften/Icons nicht geladen: ${e}`);
  }
};
