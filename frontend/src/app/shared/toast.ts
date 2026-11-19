import { Component, inject } from '@angular/core';
import { IonIcon } from '@ionic/angular/standalone';
import { addIcons } from 'ionicons';
import { checkmarkCircle } from 'ionicons/icons';
import { Toaster } from '../core/toaster';

/** Bulle de confirmation au-dessus de la barre d'onglets, annoncée aux lecteurs d'écran. */
@Component({
  selector: 'app-toast',
  imports: [IonIcon],
  styles: `
    :host {
      position: fixed; z-index: 1000; left: 0; right: 0;
      bottom: calc(98px + env(safe-area-inset-bottom));
      display: flex; justify-content: center; padding: 0 var(--gutter); pointer-events: none;
    }
    .bubble {
      display: inline-flex; align-items: center; gap: 10px; max-width: 480px;
      padding: 12px 18px 12px 14px; border-radius: 999px;
      background: var(--ink); color: #fff; font-weight: 600; font-size: 15px; line-height: 1.35;
      box-shadow: 0 12px 30px rgb(16 40 24 / 28%);
      animation: toast-in 0.42s cubic-bezier(0.3, 1.4, 0.5, 1) both;
    }
    ion-icon { font-size: 22px; color: var(--green-300); flex-shrink: 0; }
    @keyframes toast-in { from { opacity: 0; transform: translateY(16px) scale(0.92); } }
  `,
  template: `
    <div role="status" aria-live="polite">
      @if (toaster.message(); as text) {
        <span class="bubble"><ion-icon name="checkmark-circle" aria-hidden="true" />{{ text }}</span>
      }
    </div>
  `,
})
export class Toast {
  readonly toaster = inject(Toaster);
  constructor() {
    addIcons({ checkmarkCircle });
  }
}
