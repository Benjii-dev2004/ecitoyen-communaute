import { Injectable, signal } from '@angular/core';

/** Durée d'affichage d'un message de confirmation. */
export const TOAST_MS = 2800;

/**
 * Message bref qui confirme une action (A11.2, principe 4 : toujours montrer le résultat).
 * Un seul message à la fois ; le suivant remplace le précédent.
 */
@Injectable({ providedIn: 'root' })
export class Toaster {
  readonly message = signal<string | null>(null);
  private timer: ReturnType<typeof setTimeout> | undefined;

  show(text: string): void {
    clearTimeout(this.timer);
    this.message.set(text);
    this.timer = setTimeout(() => this.message.set(null), TOAST_MS);
  }
}
