import { expect, test } from '@playwright/test';
import { Call, me, mockApi } from './api-mock';

const LAZARET_ID = '11111111-1111-4111-8111-111111111111';
const REPORT_ID = '77777777-7777-4777-8777-777777777777';
const EVENT_ID = '66666666-6666-4666-8666-666666666666';
const lazaretRef = { id: LAZARET_ID, slug: 'lazaret', name: 'Lazaret' };
const can = {
  isAuthor: false, hasConfirmed: false, canConfirm: false, canResolve: false, canAddPhoto: false,
};
const summary = (overrides: Record<string, unknown> = {}) => ({
  id: REPORT_ID, category: 'DECHETS', status: 'OPEN', description: 'Tas d’ordures près de l’école',
  location: { lat: 13.535, lng: 2.075 }, quartier: lazaretRef, createdAt: '2026-11-25T08:00:00Z',
  confirmationsCount: 1, thumbUrl: '/logo.svg', ...overrides,
});
const report = (overrides: Record<string, unknown> = {}) => ({
  ...summary(), photo: { id: 'p1', url: '/logo.svg', thumbUrl: '/logo.svg' }, photoStatus: 'READY', photoRejection: null,
  afterPhotos: [], confirmationsRequired: 3, published: true, resolvedAt: null, resolvedByEvent: null, duplicateOf: null,
  rejectionKind: null, rejectedReason: null, permissions: can, ...overrides,
});
const membership = (role: string) => ({
  quartier: lazaretRef, role, isVerified: true, verifiedBy: 'GPS', joinedAt: '2026-09-01T08:00:00Z', nextChangeAt: null,
});
const signedIn = (role: string) => () => ({
  status: 200, body: { accessToken: 'jeton', expiresIn: 900, user: me({ membership: membership(role) }) },
});
const media = (status: string) => ({
  id: 'm1', purpose: 'REPORT', status, url: null, thumbUrl: null, width: null, height: null, rejectionCode: null,
  rejectionMessage: null,
});
const uploads = {
  'POST /media/uploads': () => ({
    status: 201,
    body: { media: media('PENDING_UPLOAD'), upload: { url: 'http://stockage.test/private', fields: { key: 'originals/m1' } },
      maxBytes: 10_485_760, expiresIn: 900 },
  }),
  'POST /media/m1/confirm': () => ({ status: 200, body: media('READY') }),
};
const jpeg = { name: 'tas.jpg', mimeType: 'image/jpeg', buffer: Buffer.from([0xff, 0xd8, 0xff, 0xd9]) };

test.use({ geolocation: { latitude: 13.5352, longitude: 2.0751 }, permissions: ['geolocation'] });

test.beforeEach(async ({ page }) => {
  await page.route('http://stockage.test/**', (route) => route.fulfill({ status: 204, body: '' }));
});

test('P5 / SIG-01 — signaler : photo, catégorie, position, description, puis la page du signalement', async ({ page }) => {
  test.slow();
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    'POST /reports': () => ({ status: 201, body: report({ published: false, photo: null, photoStatus: 'MISSING' }) }),
    ...uploads,
    [`GET /reports/${REPORT_ID}`]: () => ({ status: 200, body: report({ permissions: { ...can, isAuthor: true } }) }),
  }, calls);
  await page.goto('/act');
  await page.getByRole('link', { name: /Signaler un problème/ }).click();
  await expect(page.getByRole('heading', { name: 'Signaler un problème' })).toBeVisible();
  await expect(page.getByText('jamais une personne')).toBeVisible();
  const send = page.getByRole('button', { name: 'Envoyer le signalement' });
  await expect(send).toBeDisabled();
  await page.locator('app-report-form input[type=file]').setInputFiles(jpeg);
  // La position suit la photo, sur place (P5).
  await expect(page.getByText('Position choisie.')).toBeVisible();
  await page.getByRole('radio', { name: 'Dépôt d’ordures' }).click();
  await page.getByLabel('Description (facultative)').fill('Tas d’ordures près de l’école');
  await expect(page.getByText('29 / 280')).toBeVisible();
  await send.click();
  await expect(page).toHaveURL(new RegExp(`/r/${REPORT_ID}$`));
  await expect(page.getByRole('heading', { name: 'Dépôt d’ordures' })).toBeVisible();
  const created = calls.find((call) => call.key === 'POST /reports');
  expect(created?.body).toEqual({ category: 'DECHETS', description: 'Tas d’ordures près de l’école', lat: 13.5352, lng: 2.0751 });
  expect(created?.headers?.['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/);
  expect(calls.find((call) => call.key === 'POST /media/uploads')?.body).toMatchObject({
    purpose: 'REPORT', targetKind: 'report', targetId: REPORT_ID,
  });
});

test('B14 — sans réseau, le signalement attend avec sa photo et part au retour de la connexion', async ({ page, context }) => {
  test.slow();
  const calls: Call[] = [];
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    'GET /me/reports': () => ({ status: 200, body: [] }),
    'POST /reports': () => ({ status: 201, body: report({ published: false, photo: null }) }),
    ...uploads,
  }, calls);
  await page.goto('/signaler');
  await page.locator('app-report-form input[type=file]').setInputFiles(jpeg);
  await expect(page.getByText('Position choisie.')).toBeVisible();
  await page.getByRole('radio', { name: 'Caniveau bouché' }).click();
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Envoyer le signalement' }).click();
  await expect(page.getByRole('status')).toContainText('Pas de réseau : votre signalement sera envoyé dès le retour de la connexion.');
  await expect(page).toHaveURL(/\/me\/signalements$/);
  await expect(page.getByText('un signalement attend d’être envoyé')).toBeVisible();
  expect(calls.filter((call) => call.key === 'POST /reports')).toHaveLength(0);
  await context.setOffline(false);
  await expect.poll(() => calls.filter((call) => call.key === 'POST /media/m1/confirm').length, { timeout: 15_000 }).toBe(1);
  const created = calls.filter((call) => call.key === 'POST /reports');
  expect(created).toHaveLength(1);
  expect(created[0].body).toMatchObject({ category: 'CANIVEAU', lat: 13.5352, lng: 2.0751 });
  expect(created[0].headers?.['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/);
  await expect(page.getByText('un signalement attend d’être envoyé')).toHaveCount(0);
});

test('SIG-02 — « moi aussi » depuis le lieu ; trop loin, le serveur l’explique', async ({ page }) => {
  const calls: Call[] = [];
  let tries = 0;
  await mockApi(page, {
    'POST /auth/refresh': signedIn('MEMBER'),
    [`GET /reports/${REPORT_ID}`]: () => ({ status: 200, body: report({ permissions: { ...can, canConfirm: true } }) }),
    [`POST /reports/${REPORT_ID}/confirmations`]: () => {
      tries += 1;
      if (tries === 1) {
        return { status: 422, body: { error: { code: 'TOO_FAR', message: 'Vous êtes trop loin : confirmez une fois sur place, à moins de 500 m.', details: [] } } };
      }
      return { status: 201, body: report({ confirmationsCount: 2, permissions: { ...can, hasConfirmed: true } }) };
    },
  }, calls);
  await page.goto(`/r/${REPORT_ID}`);
  await expect(page.getByText('Confirmations : 1 sur 3')).toBeVisible();
  await page.getByRole('button', { name: 'Moi aussi, je le vois' }).click();
  await expect(page.getByRole('alert')).toContainText('trop loin');
  await page.getByRole('button', { name: 'Moi aussi, je le vois' }).click();
  await expect(page.getByText('Vous avez confirmé ce signalement.')).toBeVisible();
  await expect(page.getByText('Confirmations : 2 sur 3')).toBeVisible();
  expect(calls.find((call) => call.key === `POST /reports/${REPORT_ID}/confirmations`)?.body).toEqual({ lat: 13.5352, lng: 2.0751 });
});

test('CA-SIG-02 — pas de résolution sans photo « après »', async ({ page }) => {
  const calls: Call[] = [];
  let withPhoto = false;
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    [`GET /reports/${REPORT_ID}`]: () => ({
      status: 200,
      body: report({
        status: 'CONFIRMED', confirmationsCount: 3, permissions: { ...can, canResolve: true },
        afterPhotos: withPhoto ? [{ id: 'a1', url: '/logo.svg', thumbUrl: '/logo.svg' }] : [],
      }),
    }),
    [`POST /reports/${REPORT_ID}/resolve`]: () => ({
      status: 200,
      body: report({ status: 'RESOLVED', resolvedAt: '2026-11-25T10:00:00Z', afterPhotos: [{ id: 'a1', url: '/logo.svg', thumbUrl: '/logo.svg' }] }),
    }),
  }, calls);
  await page.goto(`/r/${REPORT_ID}`);
  await expect(page.getByText('Une photo « après » est obligatoire.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Marquer comme résolu' })).toBeDisabled();
  withPhoto = true;
  await page.reload();
  await page.getByRole('button', { name: 'Marquer comme résolu' }).click();
  await expect(page.getByRole('heading', { name: 'Problème résolu' })).toBeVisible();
  await expect(page.locator('.pill.status')).toHaveText('Résolu');
  expect(calls.filter((call) => call.key === `POST /reports/${REPORT_ID}/resolve`)).toHaveLength(1);
});

test('QRT-07 — la carte affiche les signalements de la zone visible, fiche au toucher', async ({ page }) => {
  const calls: Call[] = [];
  await mockApi(page, {
    'GET /quartiers/map': () => ({ status: 200, body: [] }),
    'GET /reports': () => ({ status: 200, body: { items: [summary(), summary({ id: 'r2', status: 'IN_PROGRESS', location: { lat: 13.54, lng: 2.08 } })], nextCursor: null } }),
  }, calls);
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await page.goto('/map');
  const pins = page.locator('.leaflet-pins-pane path');
  await expect(pins).toHaveCount(2);
  const query = calls.find((call) => call.key === 'GET /reports');
  expect(query).toBeTruthy();
  await page.waitForLoadState('networkidle');
  await pins.first().click({ force: true });
  await expect(page.locator('.report-sheet')).toContainText('Dépôt d’ordures');
  await page.getByRole('button', { name: 'Signalements' }).click();
  await expect(pins).toHaveCount(0);
});

test('SEA-10 — l’animateur choisit les signalements que la séance va traiter', async ({ page }) => {
  const calls: Call[] = [];
  const none = {
    canEdit: true, canCancel: true, canShowCode: false, canClose: false, canUploadPhotos: false, canRegister: false,
    canUnregister: false, canCheckIn: false, canLinkReports: true,
  };
  await mockApi(page, {
    'POST /auth/refresh': signedIn('ANIMATOR'),
    [`GET /events/${EVENT_ID}`]: () => ({
      status: 200,
      body: {
        id: EVENT_ID, type: 'SALUBRITE', title: 'Grand nettoyage', status: 'PLANNED', startsAt: '2026-12-05T07:00:00Z',
        endsAt: '2026-12-05T09:00:00Z', address: '', quartier: lazaretRef, registeredCount: 0, presentCount: 0,
        maxParticipants: null, countsForRanking: true, description: '', location: { lat: 13.535, lng: 2.075 }, equipment: '',
        createdBy: 'Ibrahim Garba', project: null, beforePhotos: [], afterPhotos: [], closedAt: null, validatedAt: null,
        moderationPending: false, cleanlinessScore: null, minAttendance: 5, minBeforePhotos: 2, minAfterPhotos: 2,
        participation: { registered: false, checkedIn: false, offline: false, countsForScore: false }, permissions: none,
      },
    }),
    [`GET /events/${EVENT_ID}/reports`]: () => ({ status: 200, body: [] }),
    'GET /reports': () => ({ status: 200, body: { items: [summary()], nextCursor: null } }),
    [`PUT /events/${EVENT_ID}/reports`]: () => ({ status: 200, body: [summary({ status: 'IN_PROGRESS' })] }),
  }, calls);
  await page.goto(`/s/${EVENT_ID}`);
  await expect(page.getByText('Choisissez les signalements que la séance va traiter')).toBeVisible();
  await page.getByRole('button', { name: 'Choisir les signalements' }).click();
  await page.getByRole('button', { name: /Dépôt d’ordures/ }).click();
  await page.getByRole('button', { name: 'Enregistrer' }).click();
  await expect(page.locator('app-event-reports app-report-row')).toContainText('En cours');
  expect(calls.find((call) => call.key === `PUT /events/${EVENT_ID}/reports`)?.body).toEqual({ reportIds: [REPORT_ID] });
  const query = calls.find((call) => call.key === 'GET /reports');
  expect(query).toBeTruthy();
});

test('SIG-04 — liste d’un quartier filtrée par état et catégorie', async ({ page }) => {
  const urls: string[] = [];
  await mockApi(page, {
    'GET /reports': (_body, url) => {
      urls.push(url.search);
      return { status: 200, body: { items: url.searchParams.get('status') === 'RESOLVED' ? [] : [summary()], nextCursor: null } };
    },
  });
  await page.addInitScript(() => localStorage.setItem('ecitoyen.onboarded', '1'));
  await page.goto(`/signalements?quartier=${LAZARET_ID}&nom=Lazaret`);
  await expect(page.getByText('Lazaret', { exact: true })).toBeVisible();
  await expect(page.locator('app-report-row')).toHaveCount(1);
  expect(urls[0]).toContain(`quartierId=${LAZARET_ID}`);
  expect(urls[0]).toContain('status=OPEN%2CCONFIRMED%2CIN_PROGRESS');
  await page.getByRole('radio', { name: 'Résolus' }).click();
  await expect(page.getByText('Aucun signalement ici.')).toBeVisible();
  await page.getByRole('radio', { name: 'Caniveau bouché' }).click();
  await expect.poll(() => urls.at(-1)).toContain('category=CANIVEAU');
});
