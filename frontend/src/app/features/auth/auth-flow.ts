import { Injectable, signal } from '@angular/core';

/** Délai avant de proposer un nouvel envoi : laisse le temps au SMS d'arriver (RG-AUTH-03). */
export const RESEND_DELAY_MS = 30_000;

/** État partagé entre l'écran du numéro et celui du code (jamais enregistré sur l'appareil). */
@Injectable({ providedIn: 'root' })
export class AuthFlow {
  readonly phone = signal('');
  readonly phoneMasked = signal('');
  readonly sentAt = signal(0);

  codeSent(phone: string, phoneMasked: string): void {
    this.phone.set(phone);
    this.phoneMasked.set(phoneMasked);
    this.sentAt.set(Date.now());
  }

  reset(): void {
    this.phoneMasked.set('');
    this.sentAt.set(0);
  }
}
