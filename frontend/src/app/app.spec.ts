import { describe, it, expect } from 'vitest';
import { routes } from './app.routes';

describe('A11.3 — navigation citoyenne', () => {
  it('expose les cinq onglets avec chargement à la demande', () => {
    const tabs = routes.find(route => route.children)?.children?.filter(route => route.loadComponent);
    expect(tabs?.map(route => route.path)).toEqual([
      'home','map','act','ranking','me','me/dons','q/:slug','q/:slug/donner','q/:slug/coffre',
      'q/:slug/projets/nouveau','p/:slug','p/:slug/modifier','q/:slug/seances/nouvelle','s/:id','s/:id/modifier',
      's/:id/qr','s/:id/pointer','pointer','me/seances','revues','revues/:id','signaler','r/:id','signalements','me/signalements','transparence',
    ]);
  });
  it('P1 — premier lancement et connexion chargés à la demande', () => {
    const entry = routes.filter(route => route.loadComponent && !route.children).map(route => route.path);
    expect(entry).toEqual(['welcome','auth/phone','auth/code','auth/name','quartier/choose','recu/:ref']);
  });
});
