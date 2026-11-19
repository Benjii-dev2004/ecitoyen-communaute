import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { Observable, catchError, finalize, map, of, shareReplay, timeout } from 'rxjs';
import { LoginOut } from '../api/models/login-out';
import { MeOut } from '../api/models/me-out';
import { SessionOut } from '../api/models/session-out';
import { AuthentificationService } from '../api/services/authentification.service';
import { MoiService } from '../api/services/moi.service';
import { LocaleStore } from './locale-store';

export type SessionStatus = 'unknown' | 'guest' | 'signed-in';

/** Au-delà, l'application démarre en visiteur plutôt que d'attendre un réseau absent. */
export const RESTORE_TIMEOUT_MS = 5000;

/**
 * Session de la PWA (B7) : le jeton d'accès reste en mémoire ; le jeton de rafraîchissement est
 * dans un cookie HttpOnly que le script ne voit jamais. Un seul renouvellement à la fois, car le
 * serveur révoque tout si un jeton déjà utilisé est présenté (RG-AUTH-05).
 */
@Injectable({ providedIn: 'root' })
export class SessionStore {
  private readonly auth = inject(AuthentificationService);
  private readonly me = inject(MoiService);
  private readonly locale = inject(LocaleStore);
  private accessToken: string | null = null;
  private refreshing: Observable<boolean> | null = null;
  private markReady!: () => void;
  private readonly whenReady = new Promise<void>((resolve) => (this.markReady = resolve));

  readonly user = signal<MeOut | null>(null);
  readonly status = signal<SessionStatus>('unknown');
  readonly signedIn = computed(() => this.status() === 'signed-in');

  constructor() {
    // B15 : la langue choisie sur l'appareil devient celle du compte (SMS dans cette langue).
    effect(() => {
      const locale = this.locale.active();
      const user = this.user();
      if (user && user.status === 'ACTIVE' && user.locale !== locale) {
        untracked(() => this.saveLocale(locale));
      }
    });
  }

  token(): string | null {
    return this.accessToken;
  }

  /** Résolue dès que l'on sait si la personne est connectée (au démarrage). */
  ready(): Promise<void> {
    return this.whenReady;
  }

  restore(): void {
    this.refresh().subscribe();
  }

  signIn(session: LoginOut | SessionOut): void {
    this.accessToken = session.accessToken;
    this.user.set(session.user);
    this.status.set('signed-in');
    this.markReady();
  }

  setUser(user: MeOut): void {
    this.user.set(user);
  }

  /** Relit le profil après une adhésion, un suivi ou une vérification. */
  reloadUser(): Observable<MeOut | null> {
    return this.me.getMe().pipe(
      map((user) => {
        this.user.set(user);
        return user;
      }),
      catchError(() => of(null)),
    );
  }

  refresh(): Observable<boolean> {
    this.refreshing ??= this.auth.refreshSession().pipe(
      timeout(RESTORE_TIMEOUT_MS),
      map((session) => {
        this.signIn(session);
        return true;
      }),
      catchError((error: unknown) => {
        // Session refusée : visiteur. Réseau absent : on garde l'état connu.
        if (error instanceof HttpErrorResponse && error.status === 401) this.clear();
        else if (this.status() === 'unknown') this.clear();
        return of(false);
      }),
      finalize(() => (this.refreshing = null)),
      shareReplay(1),
    );
    return this.refreshing;
  }

  signOut(): Observable<void> {
    return this.auth.logout().pipe(
      catchError(() => of(undefined)),
      finalize(() => this.clear()),
    );
  }

  clear(): void {
    this.accessToken = null;
    this.user.set(null);
    this.status.set('guest');
    this.markReady();
  }

  private saveLocale(locale: MeOut['locale']): void {
    this.me.updateMe({ body: { locale } }).subscribe({
      next: (user) => this.user.set(user),
      error: () => undefined,
    });
  }
}
