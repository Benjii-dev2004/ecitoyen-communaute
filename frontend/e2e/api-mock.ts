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

export interface Call {
  key: string;
  body: unknown;
  headers?: Record<string, string>;
}

/**
 * Chaque clé « MÉTHODE /chemin » renvoie { status, body } ; tout autre appel répond 404.
 * Le gestionnaire reçoit aussi l'adresse complète (paramètres de requête).
 */
export async function mockApi(
  page: Page,
  routes: Record<string, (body: unknown, url: URL) => { status: number; body?: unknown }>,
  calls: Call[] = [],
): Promise<void> {
  // Fonds de carte : aucun appel réseau pendant les tests.
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort());
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const key = `${request.method()} ${url.pathname.replace('/api/v1', '')}`;
    const body = request.postDataJSON() as unknown;
    calls.push({ key, body, headers: request.headers() });
    const answer = routes[key]?.(body, url) ?? (key === 'POST /auth/refresh' ? unauthenticated : { status: 404, body: {} });
    await route.fulfill({
      status: answer.status,
      contentType: 'application/json',
      body: answer.body === undefined ? '' : JSON.stringify(answer.body),
    });
  });
}
