import type { LabelKind, TemplateKind } from "./types";

/** Anzeige je Verwendung (Wizard, Historie, Templates) */
export const KINDS: Record<LabelKind, { label: string; short: string; route: string }> = {
  meat: { label: "Wildfleisch", short: "Fleisch", route: "/fleisch" },
  sausage: { label: "Bratwurst", short: "Wurst", route: "/bratwurst" },
  household: { label: "Haushalt", short: "Haushalt", route: "/haushalt" },
};

export const LABEL_KINDS = Object.keys(KINDS) as LabelKind[];

/** Reihenfolge der Gruppen in der Template-Übersicht */
export const TEMPLATE_KINDS: TemplateKind[] = [...LABEL_KINDS, "any"];

export const templateKindLabel = (kind: TemplateKind): string => (kind === "any" ? "Universell" : KINDS[kind].label);
