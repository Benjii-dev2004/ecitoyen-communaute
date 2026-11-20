import { Injectable, inject } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';
import { PublicConfig } from '../api/models/public-config';
import { SocleService } from '../api/services/socle.service';

/**
 * B10 — configuration publique lue une fois par lancement (montants suggérés, limites des dons…).
 * Une erreur n'est pas gardée : le prochain écran qui en a besoin la redemande.
 */
@Injectable({ providedIn: 'root' })
export class PublicConfigStore {
  readonly config$: Observable<PublicConfig> = inject(SocleService)
    .getPublicConfig()
    .pipe(shareReplay({ bufferSize: 1, refCount: false }));
}
