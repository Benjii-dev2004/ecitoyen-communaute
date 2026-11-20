import { expect, test } from '@playwright/test';
import { mockApi } from './api-mock';

const chestOpacity = (page: import('@playwright/test').Page) =>
  page.locator('app-welcome-art').first().locator('.chest').evaluate((el) => Number(getComputedStyle(el).opacity));

test('P1 — l’illustration suivante n’apparaît jamais en avance, puis s’anime pendant le glissement', async ({ page }) => {
  await mockApi(page, {});
  await page.goto('/welcome');
  await expect(page.getByRole('heading', { name: 'Bienvenue sur eCitoyen' })).toBeVisible();
  // Avant d'entrer à l'écran : cachée (pas d'état final affiché trop tôt, donc pas de clignotement).
  expect(await chestOpacity(page)).toBe(0);
  await expect(page.locator('app-welcome .slide').nth(1)).not.toHaveClass(/seen/);

  // Glissement arrêté à 30 % (aimantation coupée pour figer la position) : l'animation démarre.
  await page.locator('app-welcome .track').evaluate((track) => {
    (track as HTMLElement).style.scrollSnapType = 'none';
    (track as HTMLElement).style.scrollBehavior = 'auto';
    track.scrollLeft = track.clientWidth * 0.3;
  });
  await expect(page.locator('app-welcome .slide').nth(1)).toHaveClass(/seen/);
  await expect.poll(() => chestOpacity(page)).toBe(1);

  // Retour puis nouvel aller : l'illustration reste en place, elle ne rejoue pas son entrée.
  await page.locator('app-welcome .track').evaluate((track) => (track.scrollLeft = 0));
  await page.locator('app-welcome .track').evaluate((track) => (track.scrollLeft = track.clientWidth));
  await page.waitForTimeout(150);
  expect(await chestOpacity(page)).toBe(1);
});

test('P1 — les boutons du carrousel mènent d’écran en écran', async ({ page }) => {
  await mockApi(page, {});
  await page.goto('/welcome');
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toBeVisible();
  await expect(page.getByText('1 sur 3')).toBeVisible();
  await page.getByRole('button', { name: 'Suivant' }).click();
  await expect(page.getByRole('heading', { name: 'Chaque franc est visible' })).toBeVisible();
  // Écran précédent sorti de l'arbre d'accessibilité : un seul écran lu à la fois.
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Passer' }).click();
  await expect(page.getByRole('button', { name: 'Créer mon compte' })).toBeVisible();
});
