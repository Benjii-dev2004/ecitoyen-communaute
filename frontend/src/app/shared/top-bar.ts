import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { LanguageSelect } from './language-select';

@Component({
  selector: 'app-top-bar',
  imports: [RouterLink, TranslocoDirective, LanguageSelect],
  styles: `
    :host { display: block; background: var(--bg); }
    .brand img { display: block; width: auto; height: 42px; }
    @media (max-width: 359px) { .brand img { height: 36px; } }
  `,
  template: `
    <div class="top-bar" *transloco="let t">
      <a routerLink="/home" class="brand" [attr.aria-label]="t('brand.home')">
        <img src="/logo.svg" alt="" width="142" height="42" />
      </a>
      <app-language-select />
    </div>
  `,
})
export class TopBar {}
