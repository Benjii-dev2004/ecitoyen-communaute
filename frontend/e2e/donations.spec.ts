import { expect, test } from '@playwright/test';
import { Call, me, mockApi } from './api-mock';

const LAZARET_ID = '11111111-1111-4111-8111-111111111111';
const DONATION_ID = '33333333-3333-4333-8333-333333333333';
const HASH = 'ab'.repeat(32);
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const lazaretRef = { id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret' };

const config = () => ({
  status: 200,
  body: {
    appName: 'eCitoyen Niger', defaultLocale: 'fr', supportedLocales: ['fr', 'ha', 'dje'], currency: 'XOF',
    simulatedSms: true,
    donations: { minAmount: 100, maxAmount: 1_000_000, suggestedAmounts: [500, 1000, 2000, 5000], tipSuggestions: [100, 200, 500], simulated: true },
  },
});
const detail = (overrides: Record<string, unknown> = {}) => ({
  ...lazaretRef, communeId: 'c3', communeName: 'Niamey III', regionName: 'Niamey', state: 'OPEN', isFrozen: false,
  memberCount: 42, center: { lat: 13.535, lng: 2.075 }, description: '', acceptsDonations: true, frozenReason: '',
  frozenAt: null, populationEstimate: 12000, verifiedMemberCount: 30, followerCount: 5, fundBalance: 12500,
  score: null, team: [], ...overrides,
});
const membership = {
  quartier: lazaretRef, role: 'MEMBER', isVerified: true, verifiedBy: 'GPS', joinedAt: '2026-11-19T08:00:00Z', nextChangeAt: null,
};
const signedIn = () => ({ status: 200, body: { accessToken: 'jeton', expiresIn: 900, user: me({ membership }) } });

/** Frais estimés à 1,5 % arrondis au franc supérieur, comme le serveur (B6.1). */
function estimate(_body: unknown, url: URL) {
  const amount = Number(url.searchParams.get('amount'));
  const tip = Number(url.searchParams.get('platformTip') ?? 0);
  const covered = url.searchParams.get('coverFees') === 'true';
  const base = amount + tip;
  const total = covered ? Math.ceil(base / 0.985) : base;
  const fee = covered ? total - base : Math.ceil(base * 0.015);
  return { status: 200, body: { amount, fee, platformTip: tip, total, credited: covered ? amount : amount - fee } };
}

const donation = (body: Record<string, unknown>, status = 'PENDING') => ({
  id: DONATION_ID, shortRef: 'K7Q2MX', status, quartier: lazaretRef, project: null, amount: body['amount'],
  platformTip: body['platformTip'] ?? 0, feeAmount: 15, coverFees: body['coverFees'] ?? false,
  totalCharged: (body['amount'] as number) + ((body['platformTip'] as number) ?? 0), method: body['method'],
  createdAt: '2026-11-20T09:00:00Z', instruction: 'VALIDATE_ON_PHONE', paymentUrl: null, simulated: true,
});
const receipt = {
  shortRef: 'K7Q2MX', status: 'SUCCEEDED', quartier: lazaretRef, project: null, amount: 1000, platformTip: 0,
  feeAmount: 15, coverFees: false, totalCharged: 1000, method: 'AIRTEL_MONEY', donorDisplay: 'A*** M***',
  createdAt: '2026-11-20T09:00:00Z', confirmedAt: '2026-11-20T09:00:05Z',
  ledger: [{ seq: 42, type: 'DONATION', createdAt: '2026-11-20T09:00:05Z', hash: HASH }],
};

test('P2 / CA-DON-03 — don de 1 000 FCFA : un double toucher sur « Payer » ne crée qu’un don', async ({ page }) => {
  test.slow(); // Attente réelle d'au moins une interrogation du statut (3 s).
  const calls: Call[] = [];
  let polls = 0;
  await mockApi(page, {
    'POST /auth/refresh': signedIn,
    'GET /config/public': config,
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail() }),
    'GET /payments/fees-estimate': estimate,
    'POST /donations': (body) => ({ status: 201, body: donation(body as Record<string, unknown>) }),
    [`GET /donations/${DONATION_ID}`]: () => ({
      status: 200, body: { id: DONATION_ID, amount: 1000, status: ++polls < 2 ? 'PENDING' : 'SUCCEEDED' },
    }),
    'GET /donations/K7Q2MX/receipt': () => ({ status: 200, body: receipt }),
  }, calls);

  await page.goto('/q/lazaret');
  await page.getByRole('link', { name: 'Donner au coffre' }).click();
  await expect(page).toHaveURL(/\/q\/lazaret\/donner$/);
  await expect(page.getByRole('heading', { name: 'Combien voulez-vous donner ?' })).toBeVisible();
  await expect(page.getByText('Pour le coffre de Lazaret')).toBeVisible();
  await page.getByRole('radio', { name: /^1\s000\sFCFA$/ }).click();
  await page.getByRole('button', { name: /Continuer avec 1\s000\sFCFA/ }).click();

  await expect(page.getByRole('heading', { name: 'Comment payer ?' })).toBeVisible();
  await page.getByRole('radio', { name: /Airtel Money/ }).click();
  await expect(page.getByLabel('Numéro qui va payer')).toHaveValue('90123456');
  await page.getByRole('button', { name: 'Continuer' }).click();

  await expect(page.getByRole('heading', { name: 'Vérifiez votre don' })).toBeVisible();
  await expect(page.getByText('Affiché dans le registre : A*** M***')).toBeVisible();
  const pay = page.getByRole('button', { name: /Payer 1\s000\sFCFA/ });
  await expect(pay).toBeEnabled();
  await pay.dblclick();

  await expect(page.getByRole('heading', { name: 'Validez le paiement sur votre téléphone' })).toBeVisible();
  await expect(page.getByText('Paiement simulé')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Merci pour votre don !' })).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText('Écriture n° 42 du registre')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Voir le reçu' })).toHaveAttribute('href', '/recu/K7Q2MX');

  const created = calls.filter((call) => call.key === 'POST /donations');
  expect(created).toHaveLength(1);
  expect(created[0].headers?.['idempotency-key']).toMatch(UUID);
  expect(created[0].body).toEqual({
    quartierId: LAZARET_ID, amount: 1000, method: 'AIRTEL_MONEY', phone: '90123456', donorName: '',
    isAnonymous: false, coverFees: false, platformTip: 0,
  });
});

test('P2 — paiement refusé, puis nouvel essai avec une nouvelle clé, frais couverts et soutien', async ({ page }) => {
  const calls: Call[] = [];
  let attempt = 0;
  await mockApi(page, {
    'POST /auth/refresh': signedIn,
    'GET /config/public': config,
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail() }),
    'GET /payments/fees-estimate': estimate,
    'POST /donations': (body) => ({ status: 201, body: donation(body as Record<string, unknown>, ++attempt === 1 ? 'FAILED' : 'SUCCEEDED') }),
    'GET /donations/K7Q2MX/receipt': () => ({ status: 200, body: receipt }),
  }, calls);

  await page.goto('/q/lazaret/donner');
  await page.getByLabel('Autre montant').fill('2500');
  await expect(page.getByLabel('Autre montant')).toHaveValue(/^2\s500$/);
  await page.getByRole('button', { name: /Continuer avec 2\s500\sFCFA/ }).click();
  await page.getByRole('radio', { name: /Moov Money/ }).click();
  await page.getByRole('button', { name: 'Continuer' }).click();
  await page.getByText('Je couvre les frais de paiement').click();
  await page.getByText('Soutenir la plateforme').click();
  await expect(page.getByRole('radio', { name: /^100\sFCFA$/ })).toHaveAttribute('aria-checked', 'true');
  // 2 600 / 0,985 = 2 639,6… : le donateur paie 2 640 FCFA et le coffre reçoit 2 500 FCFA.
  await page.getByRole('button', { name: /Payer 2\s640\sFCFA/ }).click();

  await expect(page.getByRole('heading', { name: 'Le paiement n’a pas abouti' })).toBeVisible();
  await page.getByRole('button', { name: 'Réessayer' }).click();
  await expect(page.getByRole('heading', { name: 'Vérifiez votre don' })).toBeVisible();
  await page.getByRole('button', { name: /Payer 2\s640\sFCFA/ }).click();
  await expect(page.getByRole('heading', { name: 'Merci pour votre don !' })).toBeVisible();

  const created = calls.filter((call) => call.key === 'POST /donations');
  expect(created).toHaveLength(2);
  expect(created[0].body).toMatchObject({ amount: 2500, method: 'MOOV_MONEY', coverFees: true, platformTip: 100 });
  expect(created[1].headers?.['idempotency-key']).not.toBe(created[0].headers?.['idempotency-key']);
});

test('RG-DON-04 — quartier en constitution : pas de bouton « Donner », le parcours l’explique', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /config/public': config,
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail({ state: 'CONSTITUTION', acceptsDonations: false }) }),
  });
  await page.goto('/q/lazaret');
  await expect(page.getByRole('heading', { name: 'Lazaret' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Donner au coffre' })).toHaveCount(0);
  await page.goto('/q/lazaret/donner');
  await expect(page.getByRole('heading', { name: 'Dons pas encore ouverts' })).toBeVisible();
});

test('TRA-01 / DON-07 — coffre, registre public et reçu en ligne sans numéro de téléphone', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail({ fundBalance: 985 }) }),
    [`GET /quartiers/${LAZARET_ID}/ledger`]: () => ({
      status: 200,
      body: {
        balance: 985, nextCursor: null,
        items: [
          { seq: 43, type: 'PAYMENT_FEE', description: 'Frais du don K7Q2MX', amount: -15, balanceAfter: 985,
            createdAt: '2026-11-20T09:00:05Z', donationRef: null, donorDisplay: null, expenseId: null },
          { seq: 42, type: 'DONATION', description: 'Don K7Q2MX', amount: 1000, balanceAfter: 1000,
            createdAt: '2026-11-20T09:00:05Z', donationRef: 'K7Q2MX', donorDisplay: 'A*** M***', expenseId: null },
        ],
      },
    }),
    [`GET /quartiers/${LAZARET_ID}/trust`]: () => ({
      status: 200, body: { paidExpenses: 0, justifiedOnTimePercent: null, averageJustificationDays: null, flaggedCount: 0 },
    }),
    'GET /donations/K7Q2MX/receipt': () => ({ status: 200, body: receipt }),
  });

  await page.goto('/q/lazaret/coffre');
  await expect(page.getByRole('heading', { name: 'Le coffre de Lazaret' })).toBeVisible();
  await expect(page.getByText('Aucune dépense payée pour l’instant')).toBeVisible();
  const ledger = page.locator('app-ledger-entries');
  await expect(ledger).toContainText('Frais de paiement');
  await expect(ledger).toContainText('A*** M***');
  await page.getByRole('link', { name: 'Ouvrir le reçu de l’écriture n° 42' }).click();

  await expect(page).toHaveURL(/\/recu\/K7Q2MX$/);
  await expect(page.getByText('Reçu de don')).toBeVisible();
  await expect(page.getByText('Écriture n° 42', { exact: true })).toBeVisible();
  await expect(page.locator('app-receipt')).not.toContainText('90123456');
});

test('TRA-02 / TRA-04 — totaux de la plateforme et empreintes quotidiennes', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  const digest = { date: '2026-11-19', lastSeq: 43, lastHash: HASH, transactionsCount: 3 };
  await mockApi(page, {
    'GET /transparency/summary': () => ({
      status: 200,
      body: {
        collected: 1000, spent: 0, inFunds: 985, paymentFees: 15, platformContributions: 0, refunded: 0,
        donationsCount: 1, quartiersCount: 1, transactionsCount: 3, lastDigest: digest,
      },
    }),
    'GET /transparency/digests': () => ({
      status: 200, body: { hashFormat: 'seq|type|montant|hash_precedent', items: [digest] },
    }),
  });
  await page.goto('/transparence');
  await expect(page.getByRole('heading', { name: 'Chaque franc est visible.' })).toBeVisible();
  await expect(page.getByText('Dons : 1 · Écritures au registre : 3')).toBeVisible();
  await expect(page.getByText('19/11/2026')).toBeVisible();
  await page.getByText('Comment vérifier soi-même ?').click();
  await expect(page.getByText('seq|type|montant|hash_precedent')).toBeVisible();
});
