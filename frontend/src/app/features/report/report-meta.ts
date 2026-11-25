import { ReportSummaryOut } from '../../api/models/report-summary-out';

export type ReportCategory = ReportSummaryOut['category'];
export type ReportStatus = ReportSummaryOut['status'];

/** A8.7 — catégories, dans l'ordre de la spécification, avec leur icône (toujours suivie d'un mot). */
export const REPORT_CATEGORIES: readonly { id: ReportCategory; icon: string; tone: string }[] = [
  { id: 'DECHETS', icon: 'trash-outline', tone: 'orange' },
  { id: 'CANIVEAU', icon: 'rainy-outline', tone: 'blue' },
  { id: 'ECLAIRAGE', icon: 'bulb-outline', tone: 'amber' },
  { id: 'EAU', icon: 'water-outline', tone: 'blue' },
  { id: 'VOIRIE', icon: 'trail-sign-outline', tone: 'ink' },
  { id: 'AUTRE', icon: 'ellipsis-horizontal-circle-outline', tone: '' },
];

/** SIG-03 — parcours d'un signalement, affiché en étapes. */
export const REPORT_STEPS: readonly ReportStatus[] = ['OPEN', 'CONFIRMED', 'IN_PROGRESS', 'RESOLVED'];

/** Couleurs de la charte A11.1 : alerte, erreur, information, succès. */
export const STATUS_COLORS: Record<ReportStatus, string> = {
  OPEN: '#d97706',
  CONFIRMED: '#c62828',
  IN_PROGRESS: '#1565c0',
  RESOLVED: '#0f8a3c',
  REJECTED: '#7b8791',
  DUPLICATE: '#7b8791',
};

export function categoryIcon(category: ReportCategory): string {
  return REPORT_CATEGORIES.find((item) => item.id === category)?.icon ?? 'megaphone-outline';
}

/** Étape atteinte dans le parcours (0 à 3), ou -1 pour un signalement rejeté ou en doublon. */
export function stepOf(status: ReportStatus): number {
  return REPORT_STEPS.indexOf(status);
}

/** Zone visible d'une carte au format attendu par l'API : ouest,sud,est,nord (6 décimales). */
export function bboxParam(west: number, south: number, east: number, north: number): string {
  const round = (value: number) => Math.round(value * 1e6) / 1e6;
  const clamp = (value: number, limit: number) => Math.max(-limit, Math.min(limit, value));
  return [clamp(west, 180), clamp(south, 90), clamp(east, 180), clamp(north, 90)].map(round).join(',');
}

export const DESCRIPTION_MAX = 280;
