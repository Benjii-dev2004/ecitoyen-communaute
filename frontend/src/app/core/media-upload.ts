import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, concat, defer, last, map, of, switchMap, takeWhile, timer } from 'rxjs';
import { MediaOut } from '../api/models/media-out';
import { UploadIn } from '../api/models/upload-in';
import { MediasService } from '../api/services/medias.service';

export type ImageType = 'image/jpeg' | 'image/png' | 'image/webp';
export const IMAGE_TYPES: readonly ImageType[] = ['image/jpeg', 'image/png', 'image/webp'];
/** B16 — le serveur refuse au-delà de 10 Mo ; on le dit avant d'envoyer. */
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024;
/** Le traitement par le worker prend quelques secondes ; on suit son état pendant 1 min au plus. */
export const PROCESS_POLL_MS = 1500;
export const PROCESS_LIMIT_MS = 60_000;

export type UploadStep =
  | { step: 'sending' }
  | { step: 'processing'; media: MediaOut }
  | { step: 'done'; media: MediaOut };

export type PhotoProblem = 'type' | 'size';

/** Contrôle avant envoi : format d'image accepté et taille. */
export function checkPhoto(file: File): PhotoProblem | null {
  if (!IMAGE_TYPES.includes(file.type as ImageType)) return 'type';
  if (file.size > MAX_PHOTO_BYTES) return 'size';
  return null;
}

/**
 * B16 — envoi d'une photo : adresse d'envoi demandée à l'API (droits vérifiés), fichier envoyé
 * directement au stockage privé, confirmation, puis suivi du traitement jusqu'à « prêt » ou
 * « refusé » (par exemple « photo déjà utilisée », B8). Aucune donnée ne transite en clair ailleurs.
 */
@Injectable({ providedIn: 'root' })
export class MediaUploader {
  private readonly medias = inject(MediasService);
  private readonly http = inject(HttpClient);

  upload(file: File, target: Omit<UploadIn, 'mimeType' | 'sizeBytes'>): Observable<UploadStep> {
    const request: UploadIn = { ...target, mimeType: file.type as ImageType, sizeBytes: file.size };
    const sent = this.medias.requestMediaUpload({ body: request }).pipe(
      switchMap((answer) => {
        const form = new FormData();
        for (const [name, value] of Object.entries(answer.upload.fields)) form.append(name, value);
        form.append('file', file);
        return this.http.post(answer.upload.url, form, { responseType: 'text' }).pipe(map(() => answer.media.id));
      }),
      switchMap((id) => this.medias.confirmMediaUpload({ media_id: id })),
    );
    return concat(
      of<UploadStep>({ step: 'sending' }),
      sent.pipe(switchMap((media) => this.follow(media))),
    );
  }

  /** Suit le traitement ; le dernier état émis est « done » (prêt, refusé ou toujours en cours). */
  private follow(media: MediaOut): Observable<UploadStep> {
    if (media.status !== 'PROCESSING') return of({ step: 'done', media });
    const polls = timer(PROCESS_POLL_MS, PROCESS_POLL_MS).pipe(
      takeWhile((tick) => tick * PROCESS_POLL_MS < PROCESS_LIMIT_MS),
      switchMap(() => this.medias.getMedia({ media_id: media.id })),
      takeWhile((current) => current.status === 'PROCESSING', true),
    );
    return concat(
      of<UploadStep>({ step: 'processing', media }),
      defer(() => polls).pipe(
        last(undefined, media),
        map((current): UploadStep => ({ step: 'done', media: current })),
      ),
    );
  }
}
