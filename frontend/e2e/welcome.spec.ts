import { expect, test, type Page } from '@playwright/test';
import { mockApi } from './api-mock';

const chestOpacity = (page: Page) =>
  page.locator('app-welcome-art').first().locator('.chest').evaluate((el) => Number(getComputedStyle(el).opacity));

/** Décalage horizontal du rail par rapport à son cadre, en largeurs d'écran (0, -1, -2…). */
const railPosition = (page: Page) =>
  page.evaluate(() => {
    const viewport = document.querySelector('app-welcome .viewport')!.getBoundingClientRect();
    const rail = document.querySelector('app-welcome .rail')!.getBoundingClientRect();
    return Math.round(((rail.left - viewport.left) / viewport.width) * 100) / 100;
  });

/** Glisse du doigt (pointeur) depuis le milieu du carrousel, de `fraction` de sa largeur. */
async function drag(page: Page, fraction: number, release = true, steps = 12, holdMs = 0): Promise<void> {
  const box = (await page.locator('app-welcome .viewport').boundingBox())!;
  const y = box.y + box.height * 0.3;
  const startX = box.x + box.width * (fraction < 0 ? 0.85 : 0.15);
  await page.mouse.move(startX, y);
  await page.mouse.down();
  // Doigt posé un moment : un geste lent, qui n'est pas un « coup de doigt ».
  if (holdMs) await page.waitForTimeout(holdMs);
  await page.mouse.move(startX + box.width * fraction, y, { steps });
  if (release) await page.mouse.up();
}

test.beforeEach(async ({ page }) => {
  await mockApi(page, {});
  await page.goto('/welcome');
  await expect(page.getByRole('heading', { name: 'Bienvenue sur eCitoyen' })).toBeVisible();
  // L'écran de chargement, même en train de s'effacer, ne capte plus le doigt.
  const splashLetsTouchesThrough = () =>
    page.evaluate(() => {
      const splash = document.getElementById('splash');
      return !splash || getComputedStyle(splash).pointerEvents === 'none';
    });
  await expect.poll(splashLetsTouchesThrough).toBe(true);
});

test('P1 — au glissement du doigt, le dessin suivant s’anime pendant qu’il apparaît, sans clignoter', async ({ page }) => {
  // Avant d'apparaître : caché, donc jamais montré dans son état final puis relancé.
  expect(await chestOpacity(page)).toBe(0);
  await drag(page, -0.35, false);
  // Doigt encore posé : l'écran suivant est à moitié visible et son dessin s'anime déjà.
  await expect(page.locator('app-welcome .slide').nth(1)).toHaveClass(/seen/);
  await expect.poll(() => chestOpacity(page)).toBe(1);
  expect(await railPosition(page)).toBeLessThan(-0.2);
  await page.mouse.up();
  await expect.poll(() => railPosition(page)).toBe(-1);
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toBeVisible();
  // Retour en arrière puis en avant : le dessin reste en place, il ne rejoue pas son entrée.
  await drag(page, 0.6);
  await expect.poll(() => railPosition(page)).toBe(0);
  await drag(page, -0.6);
  await expect.poll(() => railPosition(page)).toBe(-1);
  expect(await chestOpacity(page)).toBe(1);
});

test('P1 — le carrousel se cale toujours sur un écran, jamais entre deux', async ({ page }) => {
  // Petit glissement lent : retour sur l'écran de départ.
  await drag(page, -0.1, true, 10, 600);
  await expect.poll(() => railPosition(page)).toBe(0);
  // Glissement franc : écran suivant.
  await drag(page, -0.4);
  await expect.poll(() => railPosition(page)).toBe(-1);
  // Coup de doigt rapide et court : écran suivant aussi.
  await drag(page, -0.12, true, 2);
  await expect.poll(() => railPosition(page)).toBe(-2);
  // Au-delà du dernier écran : résistance, puis retour sur le dernier.
  await drag(page, -0.6);
  await expect.poll(() => railPosition(page)).toBe(-3);
  await drag(page, -0.6);
  await expect.poll(() => railPosition(page)).toBe(-3);
  await expect(page.getByRole('button', { name: 'Créer mon compte' })).toBeVisible();
  // Geste vertical : aucun changement d'écran.
  const box = (await page.locator('app-welcome .viewport').boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 10, box.y + 200, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => railPosition(page)).toBe(-3);
});

test('P1 — glisser sur le choix de langue ne change pas la langue ; le toucher, si', async ({ page }) => {
  const hausa = (await page.locator('app-welcome app-language-picker').getByText('Hausa', { exact: true }).boundingBox())!;
  await page.mouse.move(hausa.x + hausa.width / 2, hausa.y + hausa.height / 2);
  await page.mouse.down();
  await page.waitForTimeout(600);
  await page.mouse.move(hausa.x + hausa.width / 2 - 50, hausa.y + hausa.height / 2, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => railPosition(page)).toBe(0);
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
  await page.locator('app-welcome app-language-picker').getByText('Zarma', { exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('lang', 'dje');
});

test('P1 — les boutons du carrousel mènent d’écran en écran', async ({ page }) => {
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toBeVisible();
  await expect(page.getByText('1 sur 3')).toBeVisible();
  await page.getByRole('button', { name: 'Suivant' }).click();
  await expect(page.getByRole('heading', { name: 'Chaque franc est visible' })).toBeVisible();
  // Écran précédent sorti de l'arbre d'accessibilité : un seul écran lu à la fois.
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Passer' }).click();
  await expect(page.getByRole('button', { name: 'Créer mon compte' })).toBeVisible();
  await expect.poll(() => railPosition(page)).toBe(-3);
});

test('P1 — avec un vrai doigt (écran tactile), le glissement suit et se cale', async ({ page }) => {
  const client = await page.context().newCDPSession(page);
  const box = (await page.locator('app-welcome .viewport').boundingBox())!;
  const y = Math.round(box.y + box.height * 0.3);
  const swipe = async (fromX: number, toX: number, steps: number, release = true) => {
    await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: fromX, y }] });
    for (let step = 1; step <= steps; step++) {
      const x = Math.round(fromX + ((toX - fromX) * step) / steps);
      await client.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y }] });
    }
    if (release) await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  };
  const right = Math.round(box.x + box.width * 0.85);
  // Doigt posé à mi-chemin : le dessin suivant s'anime déjà, le rail suit le doigt.
  await swipe(right, Math.round(right - box.width * 0.4), 10, false);
  await expect(page.locator('app-welcome .slide').nth(1)).toHaveClass(/seen/);
  await expect.poll(() => chestOpacity(page)).toBe(1);
  expect(await railPosition(page)).toBeLessThan(-0.3);
  await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await expect.poll(() => railPosition(page)).toBe(-1);
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toBeVisible();
  // Deux glissements de suite : toujours calé, jamais entre deux.
  await swipe(right, Math.round(right - box.width * 0.5), 6);
  await swipe(right, Math.round(right - box.width * 0.5), 6);
  await expect.poll(() => railPosition(page)).toBe(-3);
});
