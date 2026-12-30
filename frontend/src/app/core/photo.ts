import { toPosition, type Position } from "./map";

/** Foto für den Server: verkleinert, als JPEG-Data-URL (Aufnahmeort und andere EXIF-Daten fallen dabei weg) */
export interface PreparedPhoto {
  image: string;
  thumb: string;
  /** Aufnahmeort aus dem Original; geht nicht mit dem Foto an den Server, sondern als Position des Stücks */
  position: Position | null;
}

const MAX_SIZE = 1920;
const THUMB_SIZE = 480;
/** Zielgröße als Data-URL: bleibt unter dem 1-MB-Limit vieler Reverse Proxys */
const MAX_CHARS = 900_000;

/** Größe auf eine längste Seite von `max` verkleinern (nie vergrößern) */
export const fitSize = (w: number, h: number, max: number): [number, number] => {
  const f = Math.min(1, max / Math.max(w, h));
  return [Math.max(1, Math.round(w * f)), Math.max(1, Math.round(h * f))];
};

const toJpeg = (img: HTMLImageElement, max: number, quality: number): string => {
  const [w, h] = fitSize(img.naturalWidth, img.naturalHeight, max);
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Foto kann nicht verkleinert werden");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  ctx.drawImage(img, 0, 0, w, h);
  return canvas.toDataURL("image/jpeg", quality);
};

/** Aufnahmeort aus den EXIF-Daten (JPEG, HEIC); null, wenn keiner drinsteht */
export const photoPosition = async (file: File): Promise<Position | null> => {
  try {
    const { gps } = await import("exifr");
    const found = await gps(file);
    return found ? toPosition(found.latitude, found.longitude) : null;
  } catch {
    return null;
  }
};

export const preparePhoto = async (file: File): Promise<PreparedPhoto> => {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    try {
      await img.decode();
    } catch {
      throw new Error(`„${file.name}“ kann dieser Browser nicht als Foto öffnen`);
    }
    let image = "";
    for (const [size, quality] of [[MAX_SIZE, 0.85], [MAX_SIZE, 0.7], [1600, 0.65], [1280, 0.6]]) {
      image = toJpeg(img, size, quality);
      if (image.length <= MAX_CHARS) break;
    }
    return { image, thumb: toJpeg(img, THUMB_SIZE, 0.75), position: await photoPosition(file) };
  } finally {
    URL.revokeObjectURL(url);
  }
};
