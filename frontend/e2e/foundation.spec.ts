import { expect, test } from '@playwright/test';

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
  await expect(page.getByText('Aucun don n’est collecté dans cette version.')).toBeVisible();

  await tab(page, 'Moi').click();
  await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
});

test('B15 — la langue choisie est conservée après rechargement', async ({ page }) => {
  await page.goto('/me');
  await page.locator('app-me app-language-picker').getByText('Hausa', { exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ha');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ha');
  await expect(page.locator('app-me').getByRole('radio', { name: 'Hausa' })).toBeChecked();
  await expect(page.locator('app-me app-top-bar select')).toHaveValue('ha');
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
