import { describe, expect, it } from 'vitest';
import { REPORT_CATEGORIES, bboxParam, categoryIcon, stepOf } from './report-meta';

describe('A8.7 — signalements', () => {
  it('suit les catégories de la spécification, chacune avec son icône', () => {
    expect(REPORT_CATEGORIES.map((item) => item.id)).toEqual(['DECHETS', 'CANIVEAU', 'ECLAIRAGE', 'EAU', 'VOIRIE', 'AUTRE']);
    expect(categoryIcon('ECLAIRAGE')).toBe('bulb-outline');
  });

  it('place chaque statut dans le parcours ouvert → confirmé → en cours → résolu', () => {
    expect(stepOf('OPEN')).toBe(0);
    expect(stepOf('RESOLVED')).toBe(3);
    expect(stepOf('REJECTED')).toBe(-1);
    expect(stepOf('DUPLICATE')).toBe(-1);
  });

  it('envoie la zone visible arrondie et bornée', () => {
    expect(bboxParam(2.0123456789, 13.5, 2.2, 13.6)).toBe('2.012346,13.5,2.2,13.6');
    expect(bboxParam(-200, -95, 200, 95)).toBe('-180,-90,180,90');
  });
});
