import { describe, it, expect } from 'vitest';
import { routes } from './app.routes';

describe('A11.3 — navigation citoyenne', () => {
  it('expose les cinq onglets avec chargement à la demande', () => {
    const tabs = routes[0].children?.filter(route => route.loadComponent);
    expect(tabs?.map(route => route.path)).toEqual(['home','map','act','ranking','me']);
  });
});
