import type { Page, Route } from '@playwright/test';

/** API simulée pour les parcours de l'application (le serveur a ses propres tests, B20). */
export type Handler = (route: Route, body: unknown) => unknown;

export const me = (overrides: Record<string, unknown> = {}) => ({
  id: '00000000-0000-4000-8000-000000000001', phone: '+22790123456', fullName: 'Aïcha Moussa',
  locale: 'fr', avatarUrl: null, platformRole: 'CITIZEN', status: 'ACTIVE', points: 12, badges: [],
  quartier: null, localRole: null, membership: null, followedQuartiers: [], isProfileComplete: true,
  dateJoined: '2026-11-19T08:00:00Z', ...overrides,
});

export const unauthenticated = { status: 401, body: { error: { code: 'NOT_AUTHENTICATED', message: 'Connectez-vous.', details: [] } } };

/** Chaque clé « MÉTHODE /chemin » renvoie { status, body } ; tout autre appel répond 404. */
export async function mockApi(
  page: Page,
  routes: Record<string, (body: unknown) => { status: number; body?: unknown }>,
  calls: { key: string; body: unknown }[] = [],
): Promise<void> {
  // Fonds de carte : aucun appel réseau pendant les tests.
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort());
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const key = `${request.method()} ${new URL(request.url()).pathname.replace('/api/v1', '')}`;
    const body = request.postDataJSON() as unknown;
    calls.push({ key, body });
    const answer = routes[key]?.(body) ?? (key === 'POST /auth/refresh' ? unauthenticated : { status: 404, body: {} });
    await route.fulfill({
      status: answer.status,
      contentType: 'application/json',
      body: answer.body === undefined ? '' : JSON.stringify(answer.body),
    });
  });
}
