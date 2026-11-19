import { expect, test } from '@playwright/test';
import { me, mockApi, unauthenticated } from './api-mock';

const config = (simulatedSms = false) => ({
  status: 200,
  body: { appName: 'eCitoyen Niger', defaultLocale: 'fr', supportedLocales: ['fr', 'ha', 'dje'], currency: 'XOF', simulatedSms },
});
const sent = () => ({ status: 202, body: { phoneMasked: '+227 ** ** 34 56', expiresIn: 300 } });

test('P1 / CA-AUTH-01 — premier lancement jusqu’à l’accueil', async ({ page }) => {
  const calls: { key: string; body: unknown }[] = [];
  await mockApi(page, {
    'GET /config/public': () => config(),
    'POST /auth/otp/request': sent,
    'POST /auth/otp/verify': () => ({
      status: 200,
      body: { accessToken: 'jeton', expiresIn: 900, isNewUser: true, user: me({ fullName: '', isProfileComplete: false }) },
    }),
    'PATCH /me': (body) => ({ status: 200, body: me({ fullName: (body as { fullName: string }).fullName }) }),
    'POST /auth/logout': () => ({ status: 204 }),
  }, calls);
  const started = Date.now();

  await page.goto('/');
  await expect(page).toHaveURL(/\/welcome$/);
  await expect(page.getByRole('heading', { name: 'Bienvenue sur eCitoyen' })).toBeVisible();
  await expect(page.getByRole('radio', { name: 'Français' })).toBeChecked();
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByRole('heading', { name: 'Votre quartier a un coffre' })).toBeVisible();
  await page.getByRole('button', { name: 'Suivant' }).click();
  await expect(page.getByRole('heading', { name: 'Chaque franc est visible' })).toBeVisible();
  await page.getByRole('button', { name: 'Passer' }).click();
  await expect(page.getByRole('heading', { name: 'Agissez et faites gagner votre quartier' })).toBeVisible();
  await page.getByRole('button', { name: 'Créer mon compte' }).click();

  await expect(page).toHaveURL(/\/auth\/phone$/);
  await page.getByLabel('Numéro de téléphone').fill('90 12 34 56');
  await page.getByRole('button', { name: 'Recevoir le code' }).click();
  await expect(page).toHaveURL(/\/auth\/code$/);
  await expect(page.getByText('+227 ** ** 34 56')).toBeVisible();
  expect(calls.find((c) => c.key === 'POST /auth/otp/request')?.body).toEqual({ phone: '+22790123456', locale: 'fr' });

  await page.getByLabel('Code à 6 chiffres').fill('123456');
  await expect(page).toHaveURL(/\/auth\/name$/);
  expect(calls.find((c) => c.key === 'POST /auth/otp/verify')?.body).toEqual({ phone: '+22790123456', code: '123456', locale: 'fr' });
  await page.getByLabel('Nom complet').fill('  Aïcha   Moussa ');
  await page.getByLabel('Nom complet').press('Enter');

  // P1 : le choix du quartier suit le nom ; « Plus tard » mène à l'accueil.
  await expect(page).toHaveURL(/\/quartier\/choose\?first=1$/);
  await expect(page.getByRole('status')).toContainText('Bienvenue, Aïcha !');
  expect(calls.find((c) => c.key === 'PATCH /me')?.body).toEqual({ fullName: 'Aïcha Moussa' });
  await page.getByRole('button', { name: 'Plus tard' }).click();
  await expect(page).toHaveURL(/\/home$/);
  expect(Date.now() - started).toBeLessThan(60_000);

  await page.getByRole('tab', { name: 'Moi', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Aïcha Moussa' })).toBeVisible();
  await expect(page.getByText('+227 90 12 34 56')).toBeVisible();
  await page.getByRole('button', { name: /Se déconnecter/ }).click();
  await expect(page.getByRole('link', { name: /Créer mon compte ou me connecter/ })).toBeVisible();
  await expect(page.getByRole('status')).toContainText('Vous êtes déconnecté.');
});

test('RG-AUTH-02 — code refusé : message du serveur et nouvelle saisie', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /config/public': () => config(),
    'POST /auth/otp/request': sent,
    'POST /auth/otp/verify': () => ({
      status: 400,
      body: { error: { code: 'OTP_INVALID', message: 'Code incorrect. Il vous reste 4 essais.', details: [] } },
    }),
  });
  await page.goto('/auth/phone');
  await page.getByLabel('Numéro de téléphone').fill('1234');
  await page.getByRole('button', { name: 'Recevoir le code' }).click();
  await expect(page.getByRole('alert')).toHaveText('Un numéro du Niger compte 8 chiffres.');
  await page.getByLabel('Numéro de téléphone').fill('+33 6 12 34 56 78');
  await page.getByRole('button', { name: 'Recevoir le code' }).click();
  await page.getByLabel('Code à 6 chiffres').fill('000000');
  await expect(page.getByRole('alert')).toHaveText('Code incorrect. Il vous reste 4 essais.');
  await expect(page.getByLabel('Code à 6 chiffres')).toHaveValue('');
  await expect(page.getByRole('button', { name: /Renvoyer le code dans \d+ s/ })).toBeDisabled();
});

test('DEC-044 — mode démonstration : le code simulé se remplit d’un geste', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /config/public': () => config(true),
    'POST /auth/otp/request': sent,
    'GET /dev/sms-outbox': () => ({
      status: 200,
      body: [{ toMasked: '+227 ** ** 34 56', body: 'eCitoyen : votre code de connexion est 654321.', sentAt: '2026-11-19T08:00:00Z' }],
    }),
    'POST /auth/otp/verify': (body) => ({
      status: (body as { code: string }).code === '654321' ? 200 : 400,
      body: { accessToken: 'jeton', expiresIn: 900, isNewUser: false, user: me() },
    }),
  });
  await page.goto('/auth/phone');
  await page.getByLabel('Numéro de téléphone').fill('90123456');
  await page.getByRole('button', { name: 'Recevoir le code' }).click();
  await expect(page.getByText('Mode démonstration')).toBeVisible();
  await page.getByRole('button', { name: 'Utiliser le code reçu' }).click();
  await expect(page).toHaveURL(/\/home$/);
  await expect(page.getByRole('status')).toContainText('Bon retour, Aïcha Moussa !');
});

test('B7 — session reprise au démarrage grâce au cookie', async ({ page }) => {
  await mockApi(page, {
    'POST /auth/refresh': () => ({ status: 200, body: { accessToken: 'jeton', expiresIn: 900, user: me() } }),
  });
  await page.goto('/me');
  await expect(page).toHaveURL(/\/me$/);
  await expect(page.getByRole('heading', { name: 'Aïcha Moussa' })).toBeVisible();
  await expect(page.getByText('points gagnés')).toBeVisible();
  // Déjà connecté : l'écran du numéro renvoie à l'accueil.
  await page.goto('/auth/phone');
  await expect(page).toHaveURL(/\/home$/);
});

test('A7 — « Découvrir d’abord » : visite sans compte, présentation vue une fois', async ({ page }) => {
  await mockApi(page, { 'POST /auth/refresh': () => unauthenticated });
  await page.goto('/home');
  await expect(page).toHaveURL(/\/welcome$/);
  await page.getByRole('button', { name: 'Continuer' }).click();
  await page.getByRole('button', { name: 'Passer' }).click();
  await page.getByRole('button', { name: 'Découvrir d’abord' }).click();
  await expect(page).toHaveURL(/\/home$/);
  await page.reload();
  await expect(page).toHaveURL(/\/home$/);
  await expect(page.getByRole('heading', { level: 1, name: /Notre quartier/ })).toBeVisible();
});

test('ENF-07 — écrans de connexion sans défilement horizontal à 360 px', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await mockApi(page, { 'GET /config/public': () => config(true), 'POST /auth/otp/request': sent });
  await page.goto('/welcome');
  const overflow = () => page.evaluate(() =>
    [...document.querySelectorAll('ion-content')].some((content) => {
      const scroller = content.shadowRoot?.querySelector('.inner-scroll');
      return document.documentElement.scrollWidth > innerWidth || (!!scroller && scroller.scrollWidth > scroller.clientWidth + 1);
    }),
  );
  for (let step = 0; step < 4; step++) {
    expect(await overflow(), `présentation ${step}`).toBe(false);
    await page.locator('app-welcome .actions .btn').first().click();
  }
  await expect(page).toHaveURL(/\/auth\/phone$/);
  expect(await overflow(), 'numéro').toBe(false);
  await page.getByLabel('Numéro de téléphone').fill('90123456');
  await page.getByRole('button', { name: 'Recevoir le code' }).click();
  await expect(page.getByText('Mode démonstration')).toBeVisible();
  expect(await overflow(), 'code').toBe(false);
});
