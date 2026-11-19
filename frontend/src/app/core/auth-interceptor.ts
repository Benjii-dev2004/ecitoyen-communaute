import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { LocaleStore } from './locale-store';
import { SessionStore } from './session';

/** Routes de session : elles reposent sur le cookie, jamais sur le jeton d'accès. */
function isSessionRoute(url: string): boolean {
  return url.startsWith('/api/v1/auth/') && !url.startsWith('/api/v1/auth/action-otp/');
}

/**
 * B10 : jeton d'accès et langue sur chaque appel de l'API. Si le jeton a expiré (15 min),
 * la session est renouvelée une fois, puis l'appel est rejoué.
 */
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith('/api/')) return next(request);
  const session = inject(SessionStore);
  const locale = inject(LocaleStore);
  const sessionRoute = isSessionRoute(request.url);
  const prepare = (token: string | null): HttpRequest<unknown> =>
    request.clone({
      withCredentials: sessionRoute,
      setHeaders: {
        'Accept-Language': locale.active(),
        ...(token && !sessionRoute ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
  const token = session.token();
  return next(prepare(token)).pipe(
    catchError((error: unknown) => {
      if (!(error instanceof HttpErrorResponse) || error.status !== 401 || sessionRoute || !token) {
        return throwError(() => error);
      }
      return session
        .refresh()
        .pipe(switchMap((renewed) => (renewed ? next(prepare(session.token())) : throwError(() => error))));
    }),
  );
};
