import { expect, test } from '@playwright/test';
import { Call, me, mockApi } from './api-mock';

const LAZARET_ID = '11111111-1111-4111-8111-111111111111';
const EVENT_ID = '66666666-6666-4666-8666-666666666666';
const lazaretRef = { id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret' };
const none = {
  canEdit: false, canCancel: false, canShowCode: false, canClose: false, canUploadPhotos: false,
  canRegister: false, canUnregister: false, canCheckIn: false,
};
const nobody = { registered: false, checkedIn: false, offline: false, countsForScore: false };
const photo = (id: string, late = false) => ({ id, url: '/logo.svg', thumbUrl: '/logo.svg', late });
const sessionEvent = (overrides: Record<string, unknown> = {}) => ({
  id: EVENT_ID, type: 'SALUBRITE', title: 'Grand nettoyage de la rue', status: 'PLANNED',
  startsAt: '2026-12-05T07:00:00Z', endsAt: '2026-12-05T09:00:00Z', address: 'Place du marché', quartier: lazaretRef,
  registeredCount: 3, presentCount: 0, maxParticipants: 30, countsForRanking: true, description: 'Apportez des gants.',
  location: { lat: 13.535, lng: 2.075 }, equipment: 'Balais, sacs', createdBy: 'Ibrahim Garba', project: null,
  beforePhotos: [], afterPhotos: [], closedAt: null, validatedAt: null, moderationPending: false, cleanlinessScore: null,
  minAttendance: 5, minBeforePhotos: 2, minAfterPhotos: 2, participation: nobody, permissions: none, ...overrides,
});
const membership = (role: string) => ({
  quartier: lazaretRef, role, isVerified: true, verifiedBy: 'GPS', joinedAt: '2026-09-01T08:00:00Z', nextChangeAt: null,
});
const signedIn = (role: string) => () => ({
  status: 200, body: { accessToken: 'jeton', expiresIn: 900, user: me({ membership: membership(role) }) },
});
const config = () => ({ status: 200, body: { appName: 'eCitoyen Niger', simulatedSms: false, voteThreshold: 100_000 } });
const quartier = () => ({
  status: 200,
  body: { ...lazaretRef, communeId: 'c3', communeName: 'Niamey III', regionName: 'Niamey', state: 'OPEN', isFrozen: false,
    memberCount: 42, center: { lat: 13.535, lng: 2.075 }, description: '', acceptsDonations: true, frozenReason: '',
    frozenAt: null, populationEstimate: null, verifiedMemberCount: 30, followerCount: 5, fundBalance: 1000, score: null, team: [] },
});

test.use({ geolocation: { latitude: 13.5352, longitude: 2.0751 }, permissions: ['geolocation'] });

test('P3 / SEA-01 — l’animateur publie une séance avec son lieu sur la carte', async ({ page }) => {
  test.slow();
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    'GET /config/public': config,
    'GET /quartiers/lazaret': quartier,
    'POST /events': () => ({ status: 201, body: sessionEvent() }),
    [`GET /events/${EVENT_ID}`]: () => ({
      status: 200, body: sessionEvent({ permissions: { ...none, canEdit: true, canCancel: true } }),
    }),
  }, calls);
  await page.goto('/q/lazaret/seances/nouvelle');
  await expect(page.getByRole('heading', { name: 'Proposer une séance' })).toBeVisible();
  await page.getByRole('radio', { name: 'Plantation' }).click();
  await page.getByLabel('Titre').fill('Grand nettoyage de la rue');
  await page.getByLabel('Date').fill('2026-12-05');
  await page.getByLabel('Heure de début').fill('08:00');
  await page.getByLabel('Durée').selectOption('180');
  await expect(page.getByRole('button', { name: 'Publier la séance' })).toBeDisabled();
  await page.getByRole('button', { name: 'Ma position' }).click();
  await expect(page.getByText('Lieu placé.')).toBeVisible();
  await page.getByLabel('Adresse ou repère').fill('Place du marché');
  await page.getByRole('button', { name: 'Publier la séance' }).click();
  await expect(page).toHaveURL(new RegExp(`/s/${EVENT_ID}$`));
  await expect(page.getByRole('button', { name: 'Annuler la séance' })).toBeVisible();
  expect(calls.find((call) => call.key === 'POST /events')?.body).toMatchObject({
    type: 'PLANTATION', title: 'Grand nettoyage de la rue', address: 'Place du marché', lat: 13.5352, lng: 2.0751,
    startsAt: '2026-12-05T07:00:00.000Z', endsAt: '2026-12-05T10:00:00.000Z',
  });
});

test('P4 / SEA-02 — s’inscrire, puis pointer par le lien du QR', async ({ page }) => {
  test.slow();
  const calls: Call[] = [];
  let registered = false;
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    [`GET /events/${EVENT_ID}`]: () => ({
      status: 200,
      body: sessionEvent(registered
        ? { registeredCount: 4, participation: { ...nobody, registered: true }, permissions: { ...none, canUnregister: true } }
        : { permissions: { ...none, canRegister: true } }),
    }),
    [`POST /events/${EVENT_ID}/registration`]: () => {
      registered = true;
      return { status: 200, body: { ...nobody, registered: true } };
    },
    [`POST /events/${EVENT_ID}/checkins`]: () => ({
      status: 201, body: { registered: true, checkedIn: true, offline: false, countsForScore: true },
    }),
  }, calls);
  await page.goto(`/s/${EVENT_ID}`);
  await page.getByRole('button', { name: 'Je participe' }).click();
  await expect(page.getByRole('button', { name: 'Me désinscrire' })).toBeVisible();
  await page.goto(`/pointer?e=${EVENT_ID}&c=123456`);
  await expect(page.getByRole('heading', { name: 'Présence enregistrée' })).toBeVisible();
  expect(calls.find((call) => call.key === `POST /events/${EVENT_ID}/checkins`)?.body).toEqual({
    code: '123456', lat: 13.5352, lng: 2.0751,
  });
});

test('CA-SEA-02 — pointage trop loin : le refus du serveur est expliqué', async ({ page }) => {
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    [`POST /events/${EVENT_ID}/checkins`]: () => ({
      status: 422,
      body: { error: { code: 'CHECKIN_TOO_FAR', message: 'Vous êtes trop loin du lieu de la séance (300 m au plus).', details: [] } },
    }),
  });
  await page.goto(`/s/${EVENT_ID}/pointer`);
  await page.getByLabel('Ou saisissez le code à 6 chiffres').fill('654321');
  await page.getByRole('button', { name: 'Valider' }).click();
  await expect(page.getByRole('alert')).toContainText('trop loin');
});

test('SEA-05 — sans réseau, la présence attend et part au retour de la connexion', async ({ page, context }) => {
  test.slow();
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    [`POST /events/${EVENT_ID}/checkins`]: () => ({
      status: 201, body: { registered: true, checkedIn: true, offline: true, countsForScore: true },
    }),
  }, calls);
  await page.goto(`/s/${EVENT_ID}/pointer`);
  await expect(page.getByLabel('Ou saisissez le code à 6 chiffres')).toBeVisible();
  await context.setOffline(true);
  await page.getByLabel('Ou saisissez le code à 6 chiffres').fill('654321');
  await page.getByRole('button', { name: 'Valider' }).click();
  await expect(page.getByRole('heading', { name: 'Présence enregistrée hors ligne' })).toBeVisible();
  expect(calls.filter((call) => call.key === `POST /events/${EVENT_ID}/checkins`)).toHaveLength(0);
  await context.setOffline(false);
  await expect.poll(() => calls.filter((call) => call.key === `POST /events/${EVENT_ID}/checkins`).length, { timeout: 10_000 }).toBe(1);
  const body = calls.find((call) => call.key === `POST /events/${EVENT_ID}/checkins`)?.body as Record<string, unknown>;
  expect(body).toMatchObject({ code: '654321', offline: true, lat: 13.5352, lng: 2.0751 });
  expect(String(body['deviceTime'])).toMatch(/^\d{4}-\d{2}-\d{2}T/);
});

test('RG-SEA-03 — l’animateur affiche le QR et son code à 6 chiffres', async ({ page }) => {
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    [`GET /events/${EVENT_ID}/checkin-code`]: () => ({ status: 200, body: { code: '482913', expiresIn: 21, period: 30 } }),
  });
  await page.goto(`/s/${EVENT_ID}/qr`);
  await expect(page.getByText('482913')).toBeVisible();
  await expect(page.getByRole('img', { name: 'QR code de présence de la séance' })).toBeVisible();
});

test('RG-SEA-07 / SPEC-04 — photos en retard : clôture possible, avec avis du modérateur', async ({ page }) => {
  test.slow();
  const calls: Call[] = [];
  let closed = false;
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    [`GET /events/${EVENT_ID}`]: () => ({
      status: 200,
      body: closed
        ? sessionEvent({ status: 'DONE', moderationPending: true, presentCount: 6 })
        : sessionEvent({
            status: 'ONGOING', presentCount: 6, beforePhotos: [photo('b1'), photo('b2')],
            afterPhotos: [photo('a1', true), photo('a2', true)], permissions: { ...none, canClose: true },
          }),
    }),
    [`POST /events/${EVENT_ID}/close`]: (body) => {
      if (!(body as { acceptLate?: boolean }).acceptLate) {
        return { status: 409, body: { error: { code: 'EVENT_PHOTOS_LATE', message: 'Photos en retard.', details: [] } } };
      }
      closed = true;
      return { status: 200, body: sessionEvent({ status: 'DONE', moderationPending: true }) };
    },
  }, calls);
  await page.goto(`/s/${EVENT_ID}`);
  await expect(page.getByText('Présences : 6 sur 5')).toBeVisible();
  await page.getByRole('button', { name: 'Clôturer la séance' }).click();
  await page.getByRole('button', { name: 'Clôturer et demander l’avis d’un modérateur' }).click();
  await expect(page.getByText('Un modérateur vérifie cette séance')).toBeVisible();
  const closes = calls.filter((call) => call.key === `POST /events/${EVENT_ID}/close`);
  expect(closes.map((call) => call.body)).toEqual([{ acceptLate: false }, { acceptLate: true }]);
});

test('P7 / RG-SEA-10 — évaluer : un avis invalide exige un commentaire', async ({ page }) => {
  test.slow();
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    'GET /reviews/queue': () => ({
      status: 200,
      body: {
        claim: null,
        items: [{ id: EVENT_ID, type: 'SALUBRITE', title: 'Grand nettoyage de la rue', quartier: lazaretRef,
          startsAt: '2026-11-20T07:00:00Z', closedAt: '2026-11-20T10:00:00Z', presentCount: 7, secondReview: false }],
      },
    }),
    [`POST /reviews/${EVENT_ID}/claim`]: () => ({
      status: 200,
      body: { eventId: EVENT_ID, claimedAt: '2026-11-22T08:00:00Z', expiresAt: '2026-11-23T08:00:00Z' },
    }),
    [`GET /events/${EVENT_ID}`]: () => ({
      status: 200,
      body: sessionEvent({ status: 'DONE', presentCount: 7, beforePhotos: [photo('b1')], afterPhotos: [photo('a1')] }),
    }),
    [`POST /reviews/${EVENT_ID}`]: () => ({ status: 200, body: sessionEvent({ status: 'DONE' }) }),
  }, calls);
  await page.goto('/revues');
  await page.getByRole('button', { name: 'Prendre cette séance' }).click();
  await expect(page).toHaveURL(new RegExp(`/revues/${EVENT_ID}$`));
  await page.getByRole('radio', { name: 'Invalide' }).click();
  await page.getByRole('radio', { name: '2 sur 5' }).click();
  const send = page.getByRole('button', { name: 'Envoyer ma revue' });
  await expect(send).toBeDisabled();
  await page.getByLabel('Expliquez pourquoi (obligatoire)').fill('Les photos ne montrent pas ce lieu.');
  await send.click();
  await expect(page).toHaveURL(/\/revues$/);
  expect(calls.find((call) => call.key === `POST /reviews/${EVENT_ID}`)?.body).toEqual({
    isValid: false, cleanlinessScore: 2, comment: 'Les photos ne montrent pas ce lieu.',
  });
});

test('RG-SEA-09 — un compte non éligible voit pourquoi il ne peut pas évaluer', async ({ page }) => {
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    'GET /reviews/queue': () => ({
      status: 403,
      body: { error: { code: 'REVIEWER_NOT_ELIGIBLE', message: 'Pour évaluer une séance, il faut être membre vérifié depuis au moins 30 jours.', details: [] } },
    }),
  });
  await page.goto('/revues');
  await expect(page.getByRole('heading', { name: 'Pas encore évaluateur' })).toBeVisible();
  await expect(page.getByText('vérifié depuis au moins 30 jours')).toBeVisible();
});
