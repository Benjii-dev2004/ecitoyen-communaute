import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { of } from 'rxjs';
import { MeOut } from '../api/models/me-out';
import { authInterceptor } from './auth-interceptor';
import { appEntryGuard, markOnboarded } from './entry';
import { SessionStore } from './session';

const user = (overrides: Partial<MeOut> = {}): MeOut => ({
  id: 'u1', phone: '+22790123456', fullName: 'Aïcha Moussa', locale: 'fr', avatarUrl: null,
  platformRole: 'CITIZEN', status: 'ACTIVE', points: 0, badges: [], quartier: null, localRole: null,
  membership: null, followedQuartiers: [],
  isProfileComplete: true, dateJoined: '2026-11-19T00:00:00Z', ...overrides,
});
const session = (token: string, overrides: Partial<MeOut> = {}) => ({ accessToken: token, expiresIn: 900, user: user(overrides) });

describe('B7 — session de la PWA', () => {
  let http: HttpTestingController;
  let store: SessionStore;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: TranslocoService, useValue: { setActiveLang: () => undefined, load: () => of({}), translate: (k: string) => k } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(SessionStore);
  });
  afterEach(() => http.verify());

  it('envoie le jeton et la langue à l’API, jamais aux routes de session', () => {
    store.signIn(session('access-1'));
    const client = TestBed.inject(HttpClient);
    client.get('/api/v1/me').subscribe();
    const me = http.expectOne('/api/v1/me');
    expect(me.request.headers.get('Authorization')).toBe('Bearer access-1');
    expect(me.request.headers.get('Accept-Language')).toBe('fr');
    me.flush(user());
    client.post('/api/v1/auth/refresh', null).subscribe();
    const refresh = http.expectOne('/api/v1/auth/refresh');
    expect(refresh.request.headers.has('Authorization')).toBe(false);
    expect(refresh.request.withCredentials).toBe(true);
    refresh.flush(session('access-2'));
    client.get('/i18n/fr.json').subscribe();
    expect(http.expectOne('/i18n/fr.json').request.headers.has('Accept-Language')).toBe(false);
  });

  it('RG-AUTH-05 — un seul renouvellement pour plusieurs appels expirés, puis rejoue', () => {
    store.signIn(session('expired'));
    const client = TestBed.inject(HttpClient);
    const results: unknown[] = [];
    client.get('/api/v1/me').subscribe((value) => results.push(value));
    client.get('/api/v1/me?again').subscribe((value) => results.push(value));
    for (const request of http.match((r) => r.url.startsWith('/api/v1/me'))) {
      request.flush({ error: { code: 'NOT_AUTHENTICATED' } }, { status: 401, statusText: 'Unauthorized' });
    }
    http.expectOne('/api/v1/auth/refresh').flush(session('fresh'));
    const retried = http.match((r) => r.url.startsWith('/api/v1/me'));
    expect(retried).toHaveLength(2);
    for (const request of retried) {
      expect(request.request.headers.get('Authorization')).toBe('Bearer fresh');
      request.flush(user());
    }
    expect(results).toHaveLength(2);
  });

  it('repasse en visiteur si la session est refusée', async () => {
    store.restore();
    http.expectOne('/api/v1/auth/refresh').flush({ error: { code: 'NOT_AUTHENTICATED' } }, { status: 401, statusText: 'Unauthorized' });
    await store.ready();
    expect(store.status()).toBe('guest');
    expect(store.token()).toBeNull();
  });

  it('enregistre dans le compte la langue choisie sur l’appareil', () => {
    store.signIn(session('access', { locale: 'ha' }));
    TestBed.tick();
    const patch = http.expectOne('/api/v1/me');
    expect(patch.request.method).toBe('PATCH');
    expect(patch.request.body).toEqual({ locale: 'fr' });
    patch.flush(user({ locale: 'fr' }));
  });

  it('P1 — présentation au premier lancement, puis nom d’un compte tout neuf', async () => {
    const router = TestBed.inject(Router);
    const run = () => TestBed.runInInjectionContext(() => appEntryGuard({} as never, {} as never)) as Promise<UrlTree | boolean>;
    store.clear();
    expect(router.serializeUrl((await run()) as UrlTree)).toBe('/welcome');
    markOnboarded();
    expect(await run()).toBe(true);
    store.signIn(session('access', { isProfileComplete: false, fullName: '' }));
    expect(router.serializeUrl((await run()) as UrlTree)).toBe('/auth/name');
  });
});
