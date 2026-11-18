import { describe, it, expect, afterEach } from 'vitest';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { SocleService } from '../api/services/socle.service';

describe('B10 — contrat du client généré', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('appelle le contrat public en camelCase', () => {
    TestBed.configureTestingModule({providers:[provideHttpClient(),provideHttpClientTesting()]});
    TestBed.inject(SocleService).getPublicConfig().subscribe(config => {
      expect(config.appName).toBe('eCitoyen Niger');
      expect(config.supportedLocales).toEqual(['fr','ha','dje']);
    });
    TestBed.inject(HttpTestingController).expectOne('/api/v1/config/public').flush({
      appName:'eCitoyen Niger', defaultLocale:'fr', supportedLocales:['fr','ha','dje'], currency:'XOF'
    });
  });
});
