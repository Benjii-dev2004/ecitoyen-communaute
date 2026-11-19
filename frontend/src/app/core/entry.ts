import { HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { SessionStore } from './session';

const ONBOARDED_KEY = 'ecitoyen.onboarded';

/** Premier lancement (A11.3) : présentation vue une fois par appareil. */
export function isOnboarded(): boolean {
  try {
    return localStorage.getItem(ONBOARDED_KEY) === '1';
  } catch {
    return true;
  }
}

export function markOnboarded(): void {
  try {
    localStorage.setItem(ONBOARDED_KEY, '1');
  } catch {
    /* Navigation privée : la présentation reviendra au prochain lancement. */
  }
}

/** Onglets : présentation au premier lancement, nom demandé à un compte tout neuf (P1). */
export const appEntryGuard: CanActivateFn = async () => {
  const router = inject(Router);
  const session = inject(SessionStore);
  await session.ready();
  const user = session.user();
  if (user && !user.isProfileComplete) return router.parseUrl('/auth/name');
  if (!user && !isOnboarded()) return router.parseUrl('/welcome');
  return true;
};

/** Présentation, numéro et code : réservés aux visiteurs. */
export const guestOnlyGuard: CanActivateFn = async () => {
  const router = inject(Router);
  const session = inject(SessionStore);
  await session.ready();
  const user = session.user();
  if (!user) return true;
  return router.parseUrl(user.isProfileComplete ? '/home' : '/auth/name');
};

export const signedInGuard: CanActivateFn = async () => {
  const session = inject(SessionStore);
  await session.ready();
  return session.user() ? true : inject(Router).parseUrl('/auth/phone');
};

export interface ApiFailure {
  code: string;
  message: string | null;
}

/** Code et message traduit renvoyés par l'API (B10) ; `OFFLINE` si le serveur est injoignable. */
export function apiFailure(error: unknown): ApiFailure {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return { code: 'OFFLINE', message: null };
    const body = error.error as { error?: { code?: string; message?: string } } | null;
    if (body?.error?.code) return { code: body.error.code, message: body.error.message ?? null };
  }
  return { code: 'UNKNOWN', message: null };
}
