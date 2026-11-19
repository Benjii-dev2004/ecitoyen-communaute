import { expect, test } from '@playwright/test';
import { me, mockApi } from './api-mock';

const LAZARET_ID = '11111111-1111-4111-8111-111111111111';
const YANTALA_ID = '22222222-2222-4222-8222-222222222222';
const summary = (id: string, name: string, slug: string) => ({
  id, slug, name, communeId: 'c3', communeName: 'Niamey III', state: 'OPEN', isFrozen: false, memberCount: 42,
  center: { lat: 13.535, lng: 2.075 },
});
const lazaret = summary(LAZARET_ID, 'Lazaret', 'lazaret');
const yantala = summary(YANTALA_ID, 'Yantala', 'yantala');
const detail = (overrides: Record<string, unknown> = {}) => ({
  ...lazaret, description: '', regionName: 'Niamey', acceptsDonations: true, frozenReason: '', frozenAt: null,
  populationEstimate: 12000, verifiedMemberCount: 30, followerCount: 5, fundBalance: 12500,
  score: { seasonName: 'Novembre 2026', total: 640, eligible: true, rankNational: 3, rankCommune: 1, isFinal: false, level: 4 },
  team: [{ fullName: 'Ibrahim Garba', role: 'ANIMATOR', roleUntil: '2027-05-31' }],
  ...overrides,
});
const membership = (quartier: { id: string; slug: string; name: string }, extra: Record<string, unknown> = {}) => ({
  quartier: { id: quartier.id, slug: quartier.slug, name: quartier.name }, role: 'MEMBER', isVerified: false,
  verifiedBy: 'NONE', joinedAt: '2026-11-19T08:00:00Z', nextChangeAt: null, ...extra,
});
const session = (user: ReturnType<typeof me>) => () => ({ status: 200, body: { accessToken: 'jeton', expiresIn: 900, user } });

test.use({ geolocation: { latitude: 13.5365, longitude: 2.0762 }, permissions: ['geolocation'] });

test('P1 / CA-QRT-01 — le GPS propose Lazaret, « Rejoindre », résidence vérifiée, accueil du quartier', async ({ page }) => {
  const calls: { key: string; body: unknown }[] = [];
  let user = me();
  await mockApi(page, {
    'POST /auth/refresh': () => session(user)(),
    'GET /quartiers/locate': () => ({
      status: 200,
      body: { match: 'POLYGON', quartier: lazaret, distanceM: 0, communeId: 'c3', communeName: 'Niamey III', candidates: [] },
    }),
    [`PUT /quartiers/${LAZARET_ID}/membership`]: () => ({ status: 200, body: membership(lazaret) }),
    'POST /membership/verify-gps': () => {
      user = me({ membership: membership(lazaret, { isVerified: true, verifiedBy: 'GPS' }) });
      return { status: 200, body: user.membership };
    },
    'GET /me': () => ({ status: 200, body: user }),
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail() }),
  }, calls);

  await page.goto('/quartier/choose?first=1');
  await expect(page.getByRole('heading', { name: 'Où habitez-vous ?' })).toBeVisible();
  await page.getByRole('button', { name: 'Trouver mon quartier' }).click();
  await expect(page.getByText('Vous êtes dans ce quartier')).toBeVisible();
  await page.getByRole('button', { name: 'Rejoindre Lazaret' }).click();
  await expect(page).toHaveURL(/\/home$/);
  await expect(page.getByRole('status')).toContainText('Bienvenue à Lazaret ! Votre résidence est vérifiée.');
  expect(calls.find((c) => c.key === 'POST /membership/verify-gps')?.body).toEqual({ lat: 13.5365, lng: 2.0762 });
  const card = page.locator('app-my-quartier');
  await expect(card.getByRole('heading', { name: 'Lazaret' })).toBeVisible();
  await expect(card).toContainText('12 500');
  await expect(card).toContainText('3e');
});

test('CA-QRT-02 — un second changement dans la saison est refusé avec un message clair', async ({ page }) => {
  const user = me({ membership: membership(yantala) });
  await mockApi(page, {
    'POST /auth/refresh': session(user),
    'GET /quartiers': () => ({ status: 200, body: { items: [lazaret], nextCursor: null } }),
    [`PUT /quartiers/${LAZARET_ID}/membership`]: () => ({
      status: 409,
      body: {
        error: {
          code: 'MEMBERSHIP_CHANGE_LIMIT',
          message: 'Vous avez déjà changé de quartier cette saison. Prochain changement possible le 1 décembre 2026.',
          details: [],
        },
      },
    }),
  });
  await page.goto('/quartier/choose');
  await page.getByLabel('Ou cherchez par nom').fill('laza');
  await page.getByRole('button', { name: /Lazaret/ }).click();
  await expect(page.getByText('Vous quitterez Yantala')).toBeVisible();
  await page.getByRole('button', { name: 'Rejoindre Lazaret' }).click();
  await expect(page.getByRole('alert')).toContainText('Prochain changement possible le 1 décembre 2026.');
});

test('QRT-06 / CA-QRT-03 — page quartier : coffre, équipe, et dons fermés en constitution', async ({ page }) => {
  await mockApi(page, {
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail({ state: 'CONSTITUTION', acceptsDonations: false, fundBalance: 0, score: null }) }),
  });
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await page.goto('/q/lazaret');
  await expect(page.getByRole('heading', { level: 1, name: 'Lazaret' })).toBeVisible();
  await expect(page.getByText('En constitution', { exact: true })).toBeVisible();
  await expect(page.getByText(/les dons s’ouvriront quand il aura un animateur et deux trésoriers/)).toBeVisible();
  await expect(page.getByText('Ibrahim Garba')).toBeVisible();
  await expect(page.getByText('En qualification')).toBeVisible();
  await page.getByRole('button', { name: 'Rejoindre ce quartier' }).click();
  await expect(page).toHaveURL(/\/auth\/phone$/);
});

test('QRT-05 — suivre puis ne plus suivre un quartier', async ({ page }) => {
  let user = me({ membership: membership(yantala) });
  await mockApi(page, {
    'POST /auth/refresh': () => session(user)(),
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail() }),
    [`POST /quartiers/${LAZARET_ID}/follow`]: () => {
      user = me({ membership: membership(yantala), followedQuartiers: [{ id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret' }] });
      return { status: 200, body: { following: true, followerCount: 6 } };
    },
    [`DELETE /quartiers/${LAZARET_ID}/follow`]: () => {
      user = me({ membership: membership(yantala) });
      return { status: 200, body: { following: false, followerCount: 5 } };
    },
    'GET /me': () => ({ status: 200, body: user }),
  });
  await page.goto('/q/lazaret');
  await page.getByRole('button', { name: 'Suivre' }).click();
  await expect(page.getByRole('status')).toContainText('Vous suivez Lazaret.');
  await expect(page.getByRole('button', { name: 'Suivi' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Suivi' }).click();
  await expect(page.getByRole('status')).toContainText('Vous ne suivez plus Lazaret.');
});

test('QRT-07 — carte : toucher un quartier ouvre sa fiche rapide', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await mockApi(page, {
    'GET /quartiers/map': () => ({
      status: 200,
      body: [{
        id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret', commune: 'Niamey III', state: 'OPEN', isFrozen: false,
        memberCount: 42, center: { lat: 13.535, lng: 2.075 }, scoreLevel: 4,
        polygons: [[[[2.07, 13.53], [2.08, 13.53], [2.08, 13.54], [2.07, 13.54], [2.07, 13.53]]]],
      }],
    }),
    'GET /quartiers/lazaret': () => ({ status: 200, body: detail() }),
  });
  await page.goto('/map');
  const shape = page.locator('app-quartier-map path.leaflet-interactive');
  await expect(shape).toHaveCount(1);
  await shape.click();
  await expect(page.locator('.sheet').getByRole('heading', { name: 'Lazaret' })).toBeVisible();
  await expect(page.locator('.sheet')).toContainText('Bon score');
  await page.getByRole('link', { name: /Voir le quartier/ }).click();
  await expect(page).toHaveURL(/\/q\/lazaret$/);
});

test('RG-QRT-03 — vérifier sa résidence et parrainer un voisin depuis « Moi »', async ({ page }) => {
  const calls: { key: string; body: unknown }[] = [];
  let user = me({ membership: membership(lazaret) });
  await mockApi(page, {
    'POST /auth/refresh': () => session(user)(),
    'POST /membership/verify-gps': () => {
      user = me({ membership: membership(lazaret, { isVerified: true, verifiedBy: 'GPS' }) });
      return { status: 200, body: user.membership };
    },
    'GET /me': () => ({ status: 200, body: user }),
    'POST /membership/vouch': () => ({ status: 200, body: { voucheeVerified: false, vouches: 1 } }),
  }, calls);
  await page.goto('/me');
  await expect(page.getByText('Résidence non vérifiée')).toBeVisible();
  await page.getByRole('button', { name: /Vérifier ma résidence/ }).click();
  await expect(page.getByRole('status')).toContainText('Résidence vérifiée.');
  await expect(page.getByText('Résidence vérifiée par position')).toBeVisible();
  await page.getByLabel('Numéro de téléphone du voisin').fill('92 00 00 00');
  await page.getByRole('button', { name: 'Parrainer', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Parrainage enregistré (1 sur 2).');
  expect(calls.find((c) => c.key === 'POST /membership/vouch')?.body).toEqual({ phone: '92 00 00 00' });
});
