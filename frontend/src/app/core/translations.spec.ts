import { describe, expect, it } from 'vitest';
import fr from '../../../public/i18n/fr.json';
import ha from '../../../public/i18n/ha.json';
import dje from '../../../public/i18n/dje.json';

type Catalog = { [key: string]: string | Catalog };

function flatten(catalog: Catalog, prefix = ''): Map<string, string> {
  const entries = new Map<string, string>();
  for (const [key, value] of Object.entries(catalog)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') entries.set(path, value);
    else flatten(value, path).forEach((text, nested) => entries.set(nested, text));
  }
  return entries;
}

describe('B15 — catalogues de traduction', () => {
  const source = flatten(fr as Catalog);

  it('ne contient aucune phrase vide en français', () => {
    expect(source.size).toBeGreaterThan(100);
    for (const [key, text] of source) expect(text.trim(), key).not.toBe('');
  });

  it('respecte la typographie française et ne contient aucun caractère de contrôle', () => {
    for (const [key, text] of source) {
      expect(text, key).not.toMatch(/[\u0000-\u001f\u007f]/);
      // Espace insécable avant « : ; ? ! » : la ponctuation ne part jamais seule à la ligne.
      expect(text, key).not.toMatch(/ [:;?!]/);
    }
  });

  it.each([['ha', ha], ['dje', dje]])('%s couvre exactement les clés françaises', (_code, catalog) => {
    expect([...flatten(catalog as Catalog).keys()].sort()).toEqual([...source.keys()].sort());
  });
});
