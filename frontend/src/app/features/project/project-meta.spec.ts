import { describe, expect, it } from 'vitest';
import { MAX_PHOTO_BYTES, checkPhoto } from '../../core/media-upload';
import { acceptsDonations, categoryIcon, goalOf, progress } from './project-meta';

describe('A8.5 — projets', () => {
  it('RG-PRJ-01 / CA-PRJ-01 — l’objectif suit chaque ligne du budget', () => {
    const lines = [
      { quantity: 4, unitPrice: 7_500 },
      { quantity: 1, unitPrice: 5_000 },
    ];
    expect(goalOf(lines)).toBe(35_000);
    lines[0].quantity = 6;
    expect(goalOf(lines)).toBe(50_000);
    expect(goalOf([])).toBe(0);
  });

  it('PRJ-03 — progression bornée entre 0 et 100 %', () => {
    expect(progress(17_500, 35_000)).toBe(50);
    expect(progress(40_000, 35_000)).toBe(100);
    expect(progress(10, 0)).toBe(0);
    expect(progress(34_999, 35_000)).toBe(99);
  });

  it('RG-DON-03 — seuls les projets en collecte ou en cours reçoivent des dons', () => {
    expect(acceptsDonations('FUNDRAISING')).toBe(true);
    expect(acceptsDonations('IN_PROGRESS')).toBe(true);
    expect(acceptsDonations('VOTING')).toBe(false);
    expect(acceptsDonations('COMPLETED')).toBe(false);
  });

  it('associe une icône à chaque catégorie', () => {
    expect(categoryIcon('EAU')).toBe('water-outline');
    expect(categoryIcon('AUTRE')).toBe('sparkles-outline');
  });
});

describe('B16 — contrôle des photos avant envoi', () => {
  const file = (type: string, size: number) => new File([new Uint8Array(size)], 'photo', { type });

  it('accepte JPEG, PNG et WebP de 10 Mo au plus', () => {
    expect(checkPhoto(file('image/jpeg', 1024))).toBeNull();
    expect(checkPhoto(file('image/webp', MAX_PHOTO_BYTES))).toBeNull();
    expect(checkPhoto(file('image/gif', 10))).toBe('type');
    expect(checkPhoto(file('image/png', MAX_PHOTO_BYTES + 1))).toBe('size');
  });
});
