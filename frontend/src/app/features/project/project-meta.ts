import { ProjectOut } from '../../api/models/project-out';

export type Category = ProjectOut['category'];
export type ProjectStatus = ProjectOut['status'];

/** A8.5 — catégories des projets, chacune avec son icône et sa teinte (charte A11.1). */
export const CATEGORIES: readonly { id: Category; icon: string; tone: string }[] = [
  { id: 'SALUBRITE', icon: 'trash-outline', tone: 'green' },
  { id: 'EQUIPEMENT', icon: 'hammer-outline', tone: 'amber' },
  { id: 'ECLAIRAGE', icon: 'bulb-outline', tone: 'orange' },
  { id: 'EAU', icon: 'water-outline', tone: 'blue' },
  { id: 'VOIRIE', icon: 'trail-sign-outline', tone: 'ink' },
  { id: 'ESPACE_VERT', icon: 'leaf-outline', tone: 'green' },
  { id: 'EDUCATION', icon: 'school-outline', tone: 'blue' },
  { id: 'AUTRE', icon: 'sparkles-outline', tone: 'amber' },
];

export function categoryIcon(category: Category): string {
  return CATEGORIES.find((item) => item.id === category)?.icon ?? 'sparkles-outline';
}

/** PRJ-03 — part de l'objectif atteinte, de 0 à 100 (arrondie vers le bas, jamais au-delà). */
export function progress(collected: number, goal: number): number {
  if (goal <= 0) return 0;
  return Math.max(0, Math.min(100, Math.floor((collected / goal) * 100)));
}

/** Projets qui reçoivent des dons (RG-DON-03). */
export function acceptsDonations(status: ProjectStatus): boolean {
  return status === 'FUNDRAISING' || status === 'IN_PROGRESS';
}

/** RG-PRJ-01 — objectif = somme des lignes (quantité × prix unitaire). */
export function goalOf(lines: readonly { quantity: number; unitPrice: number }[]): number {
  return lines.reduce((total, line) => total + line.quantity * line.unitPrice, 0);
}
