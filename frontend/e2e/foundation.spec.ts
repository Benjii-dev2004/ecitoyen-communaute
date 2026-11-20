import { expect, test } from '@playwright/test';
import { mockApi } from './api-mock';

// Présentation déjà vue et API absente : ces tests portent sur les onglets du socle.
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {});
});

const tab = (page: import('@playwright/test').Page, name: string) =>
  page.getByRole('tab', { name, exact: true });

test('Écran de chargement — logo animé puis retiré', async ({ page }) => {
  await page.goto('/home');
  await expect(page.locator('#splash .ec-logo')).toBeAttached();
  await expect(page.locator('#splash')).toHaveCount(0, { timeout: 8000 });
  await expect(page.getByRole('heading', { level: 1, name: /Notre quartier/ })).toBeVisible();
});

test('A11.3 — navigation mobile par les cinq onglets', async ({ page }) => {
  await page.goto('/home');
  await expect(page.getByRole('heading', { level: 1, name: /Notre quartier/ })).toBeVisible();
  await page.getByRole('link', { name: 'Découvrir les quartiers' }).click();
  await expect(page.getByRole('heading', { name: 'Les premiers quartiers se préparent.' })).toBeVisible();

  await tab(page, 'Classement').click();
  await expect(page.getByRole('heading', { name: 'La première saison est à venir.' })).toBeVisible();

  await tab(page, 'Agir').click();
  // Visiteur sans quartier : le don commence par le choix d'un quartier (P2).
  await expect(page.getByRole('link', { name: 'Choisir un quartier' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Voir où va chaque franc' })).toHaveAttribute('href', '/transparence');

  await tab(page, 'Moi').click();
  await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
});

test('B15 — la langue choisie est conservée après rechargement', async ({ page }) => {
  await page.goto('/me');
  await page.locator('app-me app-language-picker').getByText('Hausa', { exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ha');
  // A11.2, principe 4 : le choix est confirmé à l'écran.
  await expect(page.getByRole('status')).toContainText('Hausa');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ha');
  await expect(page.locator('app-me').getByRole('radio', { name: 'Hausa' })).toBeChecked();
  await expect(page.locator('app-me app-top-bar select')).toHaveValue('ha');
});

test('Toucher l’onglet ouvert ramène en haut de la page', async ({ page }) => {
  await page.goto('/me');
  await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
  const scrollTop = () => page.locator('app-me ion-content').evaluate(
    async (content) => (await (content as HTMLElement & { getScrollElement(): Promise<HTMLElement> })
      .getScrollElement()).scrollTop,
  );
  await page.locator('app-me ion-content').evaluate(async (content) => {
    const scroller = await (content as HTMLElement & { getScrollElement(): Promise<HTMLElement> }).getScrollElement();
    scroller.scrollTo(0, 400);
  });
  await expect.poll(scrollTop).toBeGreaterThan(0);
  await expect(page.locator('app-me ion-header')).toHaveClass(/is-scrolled/);
  await tab(page, 'Moi').click();
  await expect.poll(scrollTop).toBe(0);
  await expect(page.locator('app-me ion-header')).not.toHaveClass(/is-scrolled/);
});

test('ENF-07 — aucun défilement horizontal à 360 px', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  for (const path of ['/home', '/map', '/act', '/ranking', '/me']) {
    await page.goto(path);
    await expect(page.locator('ion-tab-bar')).toBeVisible();
    const overflow = await page.evaluate(() =>
      [...document.querySelectorAll('ion-content')].some((content) => {
        const scroller = content.shadowRoot?.querySelector('.inner-scroll');
        return document.documentElement.scrollWidth > innerWidth ||
          (!!scroller && scroller.scrollWidth > scroller.clientWidth + 1);
      }),
    );
    expect(overflow, path).toBe(false);
  }
});
