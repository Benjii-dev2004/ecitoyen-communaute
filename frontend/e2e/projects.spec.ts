import { expect, test } from '@playwright/test';
import { Call, me, mockApi } from './api-mock';

const LAZARET_ID = '11111111-1111-4111-8111-111111111111';
const PROJECT_ID = '44444444-4444-4444-8444-444444444444';
const ALLOCATION_ID = '55555555-5555-4555-8555-555555555555';
const lazaretRef = { id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret' };
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

const none = {
  canEdit: false, canSubmit: false, canStart: false, canComplete: false, canCancel: false, canConfirmCancel: false,
  canRequestAllocation: false, canUploadPhotos: false,
};
const project = (overrides: Record<string, unknown> = {}) => ({
  id: PROJECT_ID, slug: 'poubelles', title: 'Poubelles pour la rue principale', category: 'SALUBRITE',
  status: 'FUNDRAISING', goalAmount: 35_000, collected: 17_500, balance: 17_500, cover: null, quartier: lazaretRef,
  startDate: null, endDate: null, createdAt: '2026-11-20T08:00:00Z', description: 'Quatre poubelles le long de la rue.',
  budget: [
    { label: 'Poubelles de 100 L', quantity: 4, unitPrice: 7_500, total: 30_000 },
    { label: 'Transport', quantity: 1, unitPrice: 5_000, total: 5_000 },
  ],
  beforePhotos: [], afterPhotos: [], createdBy: 'Ibrahim Garba', cancelledReason: '', cancelRequested: false,
  completedAt: null, allocations: [], voteThreshold: 100_000, minAfterPhotos: 2, permissions: none,
  ...overrides,
});
const ledger = () => ({
  status: 200,
  body: {
    balance: 17_500, nextCursor: null,
    items: [{ seq: 12, type: 'DONATION', description: 'Don AB12CD34', amount: 17_500, balanceAfter: 17_500,
      createdAt: '2026-11-20T09:00:00Z', donationRef: 'AB12CD34', donorDisplay: null, expenseId: null }],
  },
});
const membership = (role: string) => ({
  quartier: lazaretRef, role, isVerified: true, verifiedBy: 'GPS', joinedAt: '2026-11-01T08:00:00Z', nextChangeAt: null,
});
const signedIn = (role: string) => () => ({
  status: 200, body: { accessToken: 'jeton', expiresIn: 900, user: me({ membership: membership(role) }) },
});

test('PRJ-03 — page projet publique : progression, budget, registre et don au projet', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /projects/poubelles': () => ({ status: 200, body: project() }),
    [`GET /projects/${PROJECT_ID}/ledger`]: ledger,
    'GET /quartiers/lazaret': () => ({
      status: 200,
      body: { ...lazaretRef, communeId: 'c3', communeName: 'Niamey III', regionName: 'Niamey', state: 'OPEN', isFrozen: false,
        memberCount: 42, center: { lat: 13.5, lng: 2.1 }, description: '', acceptsDonations: true, frozenReason: '',
        frozenAt: null, populationEstimate: null, verifiedMemberCount: 30, followerCount: 5, fundBalance: 1000, score: null, team: [] },
    }),
  });
  await page.goto('/p/poubelles');
  await expect(page.getByRole('heading', { name: 'Poubelles pour la rue principale' })).toBeVisible();
  await expect(page.getByText('50 %')).toBeVisible();
  await expect(page.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '50');
  await expect(page.getByText('Poubelles de 100 L')).toBeVisible();
  await expect(page.locator('app-ledger-entries')).toContainText('Anonyme');
  await expect(page.getByRole('button', { name: 'Soumettre le projet' })).toHaveCount(0);
  await page.getByRole('link', { name: 'Donner à ce projet' }).click();
  await expect(page).toHaveURL(/\/q\/lazaret\/donner\?projet=poubelles$/);
  await expect(page.getByText('Pour le projet Poubelles pour la rue principale')).toBeVisible();
});

test('PRJ-01 / CA-PRJ-01 — l’animateur chiffre son projet ligne par ligne, l’objectif suit', async ({ page }) => {
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    'GET /config/public': () => ({ status: 200, body: { appName: 'eCitoyen Niger', defaultLocale: 'fr', supportedLocales: ['fr'], currency: 'XOF', voteThreshold: 100_000 } }),
    'POST /projects': () => ({ status: 201, body: project({ status: 'DRAFT', collected: 0, balance: 0 }) }),
    'GET /projects/poubelles': () => ({ status: 200, body: project({ status: 'DRAFT', collected: 0, balance: 0, permissions: { ...none, canEdit: true, canSubmit: true, canCancel: true, canUploadPhotos: true } }) }),
  }, calls);
  await page.goto('/q/lazaret/projets/nouveau');
  await expect(page.getByRole('heading', { name: 'Nouveau projet' })).toBeVisible();
  await page.getByLabel('Titre').fill('Poubelles pour la rue principale');
  await page.getByRole('radio', { name: 'Salubrité' }).click();
  await page.getByLabel('Ligne 1 : libellé').fill('Poubelles de 100 L');
  await page.getByLabel('Quantité').fill('4');
  await page.getByLabel('Prix unitaire (FCFA)').fill('7500');
  await expect(page.locator('.goal')).toContainText(/30\s000\sFCFA/);
  await page.getByRole('button', { name: 'Ajouter une ligne' }).click();
  await page.getByLabel('Ligne 2 : libellé').fill('Transport');
  await page.getByLabel('Prix unitaire (FCFA)').nth(1).fill('5000');
  await expect(page.locator('.goal')).toContainText(/35\s000\sFCFA/);
  await page.getByLabel('Quantité').first().fill('6');
  await expect(page.locator('.goal')).toContainText(/50\s000\sFCFA/);
  await page.getByRole('button', { name: 'Créer le brouillon' }).click();
  await expect(page).toHaveURL(/\/p\/poubelles$/);
  await expect(page.getByRole('button', { name: 'Soumettre le projet' })).toBeVisible();
  expect(calls.find((call) => call.key === 'POST /projects')?.body).toMatchObject({
    title: 'Poubelles pour la rue principale', category: 'SALUBRITE',
    budget: [{ label: 'Poubelles de 100 L', quantity: 6, unitPrice: 7_500 }, { label: 'Transport', quantity: 1, unitPrice: 5_000 }],
  });
});

test('RG-PRJ-04 — le second trésorier valide une allocation avec le code reçu par SMS', async ({ page }) => {
  const calls: Call[] = [];
  let decided = false;
  const allocation = (status: string, canDecide: boolean) => ({
    id: ALLOCATION_ID, amount: 10_000, status, requestedBy: 'Fati Hamani', decidedBy: status === 'PENDING' ? null : 'Aïcha Moussa',
    createdAt: '2026-11-20T08:00:00Z', decidedAt: null, canDecide,
  });
  await mockApi(page, {
    'POST /auth/refresh': signedIn('TREASURER'),
    'GET /config/public': () => ({ status: 200, body: { appName: 'eCitoyen Niger', simulatedSms: false, voteThreshold: 100_000 } }),
    'GET /projects/poubelles': () => ({
      status: 200,
      body: project({ allocations: [decided ? allocation('APPROVED', false) : allocation('PENDING', true)],
        permissions: { ...none, canRequestAllocation: true } }),
    }),
    [`GET /projects/${PROJECT_ID}/ledger`]: ledger,
    'POST /auth/action-otp/request': () => ({ status: 202, body: { phoneMasked: '+227 ** ** 34 56', expiresIn: 300 } }),
    'POST /auth/action-otp/verify': () => ({ status: 200, body: { actionToken: 'jeton-action-de-test', expiresIn: 300 } }),
    [`POST /allocations/${ALLOCATION_ID}/decision`]: () => {
      decided = true;
      return { status: 200, body: allocation('APPROVED', false) };
    },
  }, calls);
  await page.goto('/p/poubelles');
  await expect(page.getByText('À valider')).toBeVisible();
  await page.getByRole('button', { name: 'Valider' }).click();
  await expect(page.getByText('Code envoyé au +227 ** ** 34 56.')).toBeVisible();
  await page.getByLabel('Code à 6 chiffres').fill('123456');
  await page.getByRole('button', { name: 'Confirmer' }).click();
  await expect(page.getByText('Validée', { exact: true })).toBeVisible();
  expect(calls.find((call) => call.key === 'POST /auth/action-otp/request')?.body).toEqual({ action: 'ALLOCATION_DECISION', targetId: ALLOCATION_ID });
  const decision = calls.find((call) => call.key === `POST /allocations/${ALLOCATION_ID}/decision`);
  expect(decision?.body).toEqual({ approve: true, actionToken: 'jeton-action-de-test' });
  expect(decision?.headers?.['idempotency-key']).toMatch(UUID);
});

test('B8 — une photo « après » déjà utilisée est refusée avec un message clair', async ({ page }) => {
  await page.route('http://stockage.test/**', (route) => route.fulfill({ status: 204, body: '' }));
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    'GET /projects/poubelles': () => ({ status: 200, body: project({ status: 'IN_PROGRESS', permissions: { ...none, canComplete: true, canCancel: true, canUploadPhotos: true } }) }),
    [`GET /projects/${PROJECT_ID}/ledger`]: ledger,
    'POST /media/uploads': () => ({
      status: 201,
      body: { media: { id: 'm1', purpose: 'AFTER', status: 'PENDING_UPLOAD', url: null, thumbUrl: null, width: null, height: null,
        rejectionCode: null, rejectionMessage: null }, upload: { url: 'http://stockage.test/private', fields: { key: 'originals/m1' } },
        maxBytes: 10_485_760, expiresIn: 900 },
    }),
    'POST /media/m1/confirm': () => ({
      status: 200,
      body: { id: 'm1', purpose: 'AFTER', status: 'REJECTED', url: null, thumbUrl: null, width: null, height: null,
        rejectionCode: 'PHOTO_ALREADY_USED', rejectionMessage: 'Cette photo a déjà été utilisée sur la plateforme. Prenez une nouvelle photo.' },
    }),
  });
  await page.goto('/p/poubelles');
  await expect(page.getByRole('button', { name: 'Terminer le projet' })).toBeDisabled();
  await expect(page.getByText('Ajoutez encore 2 photo(s) « après » pour terminer.')).toBeVisible();
  const after = page.locator('app-photo-picker').nth(1);
  await after.locator('input[type=file]').setInputFiles({ name: 'apres.jpg', mimeType: 'image/jpeg', buffer: Buffer.from([0xff, 0xd8, 0xff]) });
  await expect(after.getByRole('alert')).toContainText('Cette photo a déjà été utilisée');
});
