import { Component, DestroyRef, ElementRef, computed, inject, input, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { IonContent, IonHeader, IonIcon } from '@ionic/angular/standalone';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { addIcons } from 'ionicons';
import {
  alertCircle, arrowBack, arrowForward, cardOutline, checkmark, eyeOffOutline, heart, lockClosedOutline,
  phonePortraitOutline, sparklesOutline, walletOutline,
} from 'ionicons/icons';
import { Subscription, catchError, debounceTime, map, of, startWith, switchMap } from 'rxjs';
import { DonationIn } from '../../api/models/donation-in';
import { DonationOut } from '../../api/models/donation-out';
import { QuartierDetail } from '../../api/models/quartier-detail';
import { ReceiptOut } from '../../api/models/receipt-out';
import { DonsService } from '../../api/services/dons.service';
import { ProjetsService } from '../../api/services/projets.service';
import { ProjectOut } from '../../api/models/project-out';
import { QuartiersService } from '../../api/services/quartiers.service';
import { apiFailure } from '../../core/entry';
import { PublicConfigStore } from '../../core/public-config';
import { SessionStore } from '../../core/session';
import { FcfaPipe, formatCount } from '../../shared/format';
import { TopBar } from '../../shared/top-bar';
import {
  DonationStatus, METHODS, PaymentMethod, isInternational, isMobileMethod, localPhone, maskName, newIdempotencyKey,
  parseAmount, pollStatus,
} from './donation';
import { DonationOutcome } from './donation-outcome';

type Step = 'amount' | 'payment' | 'summary' | 'waiting' | 'done';
type Load = { state: 'loading' } | { state: 'error'; notFound: boolean } | { state: 'ready'; quartier: QuartierDetail };

const STEPS: Step[] = ['amount', 'payment', 'summary'];

/**
 * P2 — faire un don : montant → opérateur et numéro → options et récapitulatif → « Payer » →
 * attente de la validation sur le téléphone → confirmation avec la ligne du registre public.
 * Une seule action par écran, de gros boutons, le résultat toujours montré (A11.2).
 */
@Component({
  selector: 'app-donate',
  imports: [IonHeader, IonContent, IonIcon, RouterLink, TranslocoDirective, TopBar, FcfaPipe, DonationOutcome],
  styleUrl: './donate.page.scss',
  template: `
    <ion-header class="ion-no-border"><app-top-bar /></ion-header>
    <ion-content>
      <ng-container *transloco="let m; read: 'money'">
      <div class="donate" *transloco="let t; read: 'donate'">
        @switch (load().state) {
          @case ('loading') {
            <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span><span class="shimmer"></span></div>
          }
          @case ('error') {
            <section class="closed">
              <span class="icon-tile orange"><ion-icon name="alert-circle" aria-hidden="true" /></span>
              <h1 tabindex="-1">{{ notFound() ? t('notFoundTitle') : t('errorTitle') }}</h1>
              <p>{{ notFound() ? t('notFoundText') : t('errorText') }}</p>
              <a class="btn btn-primary btn-block" routerLink="/map">{{ t('backToMap') }}</a>
            </section>
          }
          @case ('ready') {
            @let q = quartier()!;
            @if (project() === undefined) {
              <div class="skeleton" aria-busy="true"><span class="shimmer"></span><span class="shimmer"></span></div>
            } @else if (projectClosed()) {
              <section class="closed">
                <span class="icon-tile"><ion-icon name="lock-closed-outline" aria-hidden="true" /></span>
                <h1 tabindex="-1">{{ t('projectClosedTitle') }}</h1>
                <p>{{ t('projectClosedText', { title: project()!.title, name: q.name }) }}</p>
                <a class="btn btn-primary btn-block" [routerLink]="['/q', q.slug, 'donner']">{{ t('donateCoffre', { name: q.name }) }}</a>
              </section>
            } @else if (!q.acceptsDonations) {
              <section class="closed">
                <span class="icon-tile"><ion-icon name="lock-closed-outline" aria-hidden="true" /></span>
                <h1 tabindex="-1">{{ t('closedTitle') }}</h1>
                <p>{{ t('closedText', { name: q.name }) }}</p>
                <a class="btn btn-primary btn-block" [routerLink]="['/q', q.slug]">{{ t('backToQuartier') }}</a>
              </section>
            } @else {
              @if (stepIndex() >= 0) {
                <nav class="topline">
                  <button type="button" class="back" (click)="back()">
                    <ion-icon name="arrow-back" aria-hidden="true" />{{ t('back') }}
                  </button>
                  <ol class="progress" [attr.aria-label]="t('progress', { step: stepIndex() + 1, total: steps.length })">
                    @for (item of steps; track item; let i = $index) {
                      <li [class.done]="i < stepIndex()" [class.current]="i === stepIndex()"></li>
                    }
                  </ol>
                </nav>
                <p class="destination">
                  <ion-icon name="heart" aria-hidden="true" />{{ project() ? t('destinationProject', { title: place() }) : t('destination', { name: q.name }) }}
                </p>
              }

              @switch (step()) {
                @case ('amount') {
                  <section class="screen" aria-labelledby="donate-title">
                    <h1 id="donate-title" tabindex="-1">{{ t('amountTitle') }}</h1>
                    <p class="lead">{{ t('amountText') }}</p>
                    @if (config(); as c) {
                      <div class="amounts" role="radiogroup" [attr.aria-label]="t('amountTitle')">
                        @for (value of c.suggestedAmounts; track value; let i = $index) {
                          <button type="button" class="amount choice" role="radio" [attr.aria-checked]="amount() === value && !custom()"
                            [class.on]="amount() === value && !custom()" [style.--d]="i * 50 + 'ms'" (click)="pick(value)">
                            <strong class="num">{{ value | fcfa }}</strong>
                            <span class="tick" aria-hidden="true"><ion-icon name="checkmark" /></span>
                          </button>
                        }
                      </div>
                    }
                    <label class="field other">
                      <span class="field-label">{{ t('otherAmount') }}</span>
                      <span class="input-box" [class.invalid]="amountError()">
                        <input type="text" inputmode="numeric" name="amount" autocomplete="off" maxlength="11"
                          [placeholder]="t('otherPlaceholder')" [value]="custom()" (input)="type($any($event.target))"
                          [attr.aria-invalid]="!!amountError()" aria-describedby="amount-hint" />
                        <span class="suffix" aria-hidden="true">FCFA</span>
                      </span>
                    </label>
                    @if (amountError(); as message) {
                      <p class="alert" role="alert" id="amount-hint"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
                    } @else if (config(); as c) {
                      <p class="hint" id="amount-hint">{{ t('limits', { min: (c.minAmount | fcfa), max: (c.maxAmount | fcfa) }) }}</p>
                    }
                    <div class="spacer"></div>
                    <button type="button" class="btn btn-primary btn-block" [disabled]="!amountValid()" (click)="go('payment')">
                      {{ amount() ? t('continueWith', { amount: (amount()! | fcfa) }) : t('continue') }}
                      <span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
                    </button>
                  </section>
                }

                @case ('payment') {
                  <section class="screen" aria-labelledby="donate-title">
                    <h1 id="donate-title" tabindex="-1">{{ t('methodTitle') }}</h1>
                    <p class="lead">{{ t('methodText') }}</p>
                    <div class="methods" role="radiogroup" [attr.aria-label]="t('methodTitle')">
                      @for (item of methods; track item.id; let i = $index) {
                        <button type="button" class="method choice" role="radio" [attr.aria-checked]="method() === item.id"
                          [class.on]="method() === item.id" [style.--d]="i * 50 + 'ms'" (click)="choose(item.id)">
                          <span class="icon-tile sm" [class]="item.tone"><ion-icon [name]="item.icon" aria-hidden="true" /></span>
                          <span class="method-text">
                            <strong>{{ m('methods.' + item.id) }}</strong>
                            <span>{{ t(item.mobile ? 'mobileHint' : 'cardHint') }}</span>
                          </span>
                          <span class="tick" aria-hidden="true"><ion-icon name="checkmark" /></span>
                        </button>
                      }
                    </div>
                    @if (mobile()) {
                      <label class="field phone">
                        <span class="field-label">{{ t('phoneLabel') }}</span>
                        <span class="input-box" [class.invalid]="phoneMissing()">
                          @if (!international()) {
                            <span class="prefix" aria-hidden="true">+227</span>
                          }
                          <input type="tel" name="phone" inputmode="tel" autocomplete="tel" maxlength="24"
                            [placeholder]="t('phonePlaceholder')" [value]="phone()" (input)="phone.set($any($event.target).value)"
                            aria-describedby="phone-hint" />
                        </span>
                      </label>
                      <p class="hint" id="phone-hint">{{ t('phoneHint') }}</p>
                    }
                    <div class="spacer"></div>
                    <button type="button" class="btn btn-primary btn-block" [disabled]="!paymentValid()" (click)="go('summary')">
                      {{ t('continue') }}<span class="chip-icon"><ion-icon name="arrow-forward" aria-hidden="true" /></span>
                    </button>
                  </section>
                }

                @case ('summary') {
                  <section class="screen" aria-labelledby="donate-title">
                    <h1 id="donate-title" tabindex="-1">{{ t('summaryTitle') }}</h1>

                    <div class="options card">
                      <label class="toggle">
                        <span class="icon-tile sm ink"><ion-icon name="eye-off-outline" aria-hidden="true" /></span>
                        <span class="toggle-text">
                          <strong>{{ t('anonymous') }}</strong>
                          <span>{{ anonymous() || !publicName() ? t('anonymousOn') : t('anonymousOff', { name: publicName() }) }}</span>
                        </span>
                        <input type="checkbox" role="switch" [checked]="anonymous()" (change)="anonymous.set($any($event.target).checked)" />
                        <span class="switch" aria-hidden="true"></span>
                      </label>
                      @if (!session.user() && !anonymous()) {
                        <label class="field name">
                          <span class="field-label">{{ t('nameLabel') }}</span>
                          <span class="input-box small">
                            <input type="text" name="donorName" autocomplete="name" maxlength="120" [value]="donorName()"
                              (input)="donorName.set($any($event.target).value)" [placeholder]="t('namePlaceholder')" />
                          </span>
                        </label>
                      }
                      <label class="toggle">
                        <span class="icon-tile sm orange"><ion-icon name="wallet-outline" aria-hidden="true" /></span>
                        <span class="toggle-text">
                          <strong>{{ t('coverFees') }}</strong>
                          <span>{{ coverFees() ? t('coverFeesOn') : t('coverFeesOff') }}</span>
                        </span>
                        <input type="checkbox" role="switch" [checked]="coverFees()" (change)="coverFees.set($any($event.target).checked)" />
                        <span class="switch" aria-hidden="true"></span>
                      </label>
                      <label class="toggle">
                        <span class="icon-tile sm blue"><ion-icon name="sparkles-outline" aria-hidden="true" /></span>
                        <span class="toggle-text">
                          <strong>{{ t('tip') }}</strong>
                          <span>{{ t('tipText') }}</span>
                        </span>
                        <input type="checkbox" role="switch" [checked]="tipOn()" (change)="toggleTip($any($event.target).checked)" />
                        <span class="switch" aria-hidden="true"></span>
                      </label>
                      @if (tipOn() && config(); as c) {
                        <div class="tips" role="radiogroup" [attr.aria-label]="t('tip')">
                          @for (value of c.tipSuggestions; track value) {
                            <button type="button" class="tip-chip choice" role="radio" [attr.aria-checked]="tip() === value"
                              [class.on]="tip() === value" (click)="tip.set(value)">{{ value | fcfa }}</button>
                          }
                        </div>
                      }
                    </div>

                    <dl class="bill card" aria-live="polite">
                      <div><dt>{{ t('billDonation') }}</dt><dd class="num">{{ amount()! | fcfa }}</dd></div>
                      <div class="fee">
                        <dt>{{ coverFees() ? t('billFeesAdded') : t('billFeesDeducted') }}</dt>
                        <dd class="num">{{ estimate() ? (estimate()!.fee | fcfa) : '…' }}</dd>
                      </div>
                      @if (platformTip()) {
                        <div><dt>{{ t('billTip') }}</dt><dd class="num">{{ platformTip() | fcfa }}</dd></div>
                      }
                      <div class="total"><dt>{{ t('billTotal', { method: m('methods.' + method()) }) }}</dt>
                        <dd class="num">{{ estimate() ? (estimate()!.total | fcfa) : '…' }}</dd></div>
                      <div class="credited"><dt>{{ project() ? t('billCreditedProject', { title: place() }) : t('billCredited', { name: q.name }) }}</dt>
                        <dd class="num">{{ estimate() ? (estimate()!.credited | fcfa) : '…' }}</dd></div>
                    </dl>
                    <p class="hint">{{ t('feesNote') }}</p>

                    @if (error(); as message) {
                      <p class="alert" role="alert"><ion-icon name="alert-circle" aria-hidden="true" />{{ message }}</p>
                    }
                    <div class="spacer"></div>
                    <button type="button" class="btn btn-accent btn-block pay" [disabled]="busy() || !estimate()" (click)="pay()">
                      @if (busy()) {
                        <span class="spinner" aria-hidden="true"></span>
                      } @else {
                        <ion-icon name="lock-closed-outline" aria-hidden="true" />
                      }
                      {{ estimate() ? t('pay', { total: (estimate()!.total | fcfa) }) : t('payPlain') }}
                    </button>
                    <p class="privacy"><ion-icon name="lock-closed-outline" aria-hidden="true" />{{ t('privacy') }}</p>
                  </section>
                }

                @default {
                  <app-donation-outcome [donation]="donation()!" [quartier]="q" [status]="status()" [slow]="slow()"
                    [receipt]="receipt()" [signedIn]="!!session.user()" [place]="place()"
                    [ledgerLink]="project() ? ['/p', project()!.slug] : ['/q', q.slug, 'coffre']" (retry)="retry()" />
                }
              }
            }
          }
        }
      </div>
      </ng-container>
    </ion-content>
  `,
})
export class DonatePage {
  private readonly quartiers = inject(QuartiersService);
  private readonly dons = inject(DonsService);
  private readonly projets = inject(ProjetsService);
  private readonly router = inject(Router);
  private readonly transloco = inject(TranslocoService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly content = viewChild(IonContent);
  readonly session = inject(SessionStore);
  /** Paramètre de route (`withComponentInputBinding`). */
  readonly slug = input.required<string>();
  /** DON-02 — don à un projet : `?projet=<adresse courte>` ; sinon, au coffre du quartier. */
  readonly projet = input<string>();
  /** `undefined` pendant le chargement, `null` sans projet (ou introuvable). */
  readonly project = toSignal(
    toObservable(this.projet).pipe(
      switchMap((ref) =>
        ref
          ? this.projets.getProject({ ref }).pipe(
              map((project): ProjectOut | null => project),
              catchError(() => of(null)),
              startWith(undefined),
            )
          : of(null),
      ),
    ),
    { initialValue: undefined as ProjectOut | null | undefined },
  );
  readonly projectClosed = computed(() => {
    const project = this.project();
    return !!project && project.status !== 'FUNDRAISING' && project.status !== 'IN_PROGRESS';
  });
  /** Nom affiché de la destination : le projet, sinon le quartier. */
  readonly place = computed(() => this.project()?.title ?? this.quartier()?.name ?? '');

  readonly steps = STEPS;
  readonly methods = METHODS;
  readonly load = toSignal(
    toObservable(this.slug).pipe(
      switchMap((slug) =>
        this.quartiers.getQuartier({ slug }).pipe(
          map((quartier): Load => ({ state: 'ready', quartier })),
          catchError((error: { status?: number }) => of<Load>({ state: 'error', notFound: error.status === 404 })),
          startWith<Load>({ state: 'loading' }),
        ),
      ),
    ),
    { initialValue: { state: 'loading' } as Load },
  );
  readonly quartier = computed(() => {
    const load = this.load();
    return load.state === 'ready' ? load.quartier : null;
  });
  readonly notFound = computed(() => {
    const load = this.load();
    return load.state === 'error' && load.notFound;
  });
  readonly config = toSignal(
    inject(PublicConfigStore).config$.pipe(
      map((config) => config.donations),
      catchError(() => of(null)),
    ),
    { initialValue: null },
  );

  readonly step = signal<Step>('amount');
  readonly stepIndex = computed(() => STEPS.indexOf(this.step()));
  readonly amount = signal<number | null>(null);
  readonly custom = signal('');
  readonly method = signal<PaymentMethod | null>(null);
  readonly phone = signal(localPhone(this.session.user()?.phone));
  readonly anonymous = signal(false);
  readonly donorName = signal('');
  readonly coverFees = signal(false);
  readonly tipOn = signal(false);
  readonly tip = signal(0);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly donation = signal<DonationOut | null>(null);
  readonly status = signal<DonationStatus>('PENDING');
  readonly slow = signal(false);
  readonly receipt = signal<ReceiptOut | null>(null);

  readonly mobile = computed(() => isMobileMethod(this.method()));
  readonly international = computed(() => isInternational(this.phone()));
  readonly phoneMissing = computed(() => this.mobile() && !this.phone().trim());
  readonly platformTip = computed(() => (this.tipOn() ? this.tip() : 0));
  readonly amountError = computed(() => {
    const amount = this.amount();
    const config = this.config();
    if (amount === null || !config) return null;
    const limits = { min: formatCount(config.minAmount), max: formatCount(config.maxAmount) };
    if (amount < config.minAmount) return this.transloco.translate('donate.amountMin', limits);
    if (amount > config.maxAmount) return this.transloco.translate('donate.amountMax', limits);
    return null;
  });
  readonly amountValid = computed(() => !!this.amount() && !this.amountError());
  readonly paymentValid = computed(() => !!this.method() && !this.phoneMissing());
  /** Nom affiché publiquement (RG-DON-05) : celui du compte, sinon celui saisi. */
  readonly publicName = computed(() => maskName(this.session.user()?.fullName ?? this.donorName()));

  private readonly estimateQuery = computed(() => {
    const amount = this.amount();
    const method = this.method();
    if (!amount || !method || this.amountError()) return null;
    return { amount, method, coverFees: this.coverFees(), platformTip: this.platformTip() };
  });
  readonly estimate = toSignal(
    toObservable(this.estimateQuery).pipe(
      debounceTime(150),
      switchMap((query) => (query ? this.dons.estimateFees(query).pipe(catchError(() => of(null))) : of(null))),
    ),
    { initialValue: null },
  );

  /** RG-DON-07 — clé de la tentative en cours et contenu qu'elle couvre. */
  private attempt: { key: string; body: string } | null = null;
  private polling: Subscription | null = null;

  constructor() {
    addIcons({
      alertCircle, arrowBack, arrowForward, cardOutline, checkmark, eyeOffOutline, heart, lockClosedOutline,
      phonePortraitOutline, sparklesOutline, walletOutline,
    });
  }

  pick(value: number): void {
    this.custom.set('');
    this.amount.set(value);
  }

  /** Montant libre : chiffres seulement, groupés par milliers pendant la saisie. */
  type(field: HTMLInputElement): void {
    const value = parseAmount(field.value);
    const shown = value === null ? '' : formatCount(value);
    if (field.value !== shown) field.value = shown;
    this.custom.set(shown);
    this.amount.set(value);
  }

  choose(method: PaymentMethod): void {
    this.method.set(method);
  }

  toggleTip(on: boolean): void {
    this.tipOn.set(on);
    if (on && !this.tip()) this.tip.set(this.config()?.tipSuggestions[0] ?? 0);
  }

  go(step: Step): void {
    this.error.set(null);
    this.step.set(step);
    void this.content()?.scrollToTop(220);
    // Le lecteur d'écran annonce le titre du nouvel écran.
    setTimeout(() => this.host.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true }));
  }

  back(): void {
    const index = this.stepIndex();
    if (index > 0) this.go(STEPS[index - 1]);
    else void this.router.navigate(['/q', this.slug()]);
  }

  pay(): void {
    const quartier = this.quartier();
    const method = this.method();
    const amount = this.amount();
    if (this.busy() || !quartier || !method || !amount) return;
    const project = this.project();
    const body: DonationIn = {
      ...(project ? { projectId: project.id } : { quartierId: quartier.id }),
      amount,
      method,
      phone: this.mobile() ? this.phone().trim() : '',
      donorName: this.session.user() ? '' : this.donorName().trim(),
      isAnonymous: this.anonymous(),
      coverFees: this.coverFees(),
      platformTip: this.platformTip(),
    };
    const signature = JSON.stringify(body);
    if (this.attempt?.body !== signature) this.attempt = { key: newIdempotencyKey(), body: signature };
    this.busy.set(true);
    this.error.set(null);
    this.dons.createDonation({ 'Idempotency-Key': this.attempt.key, body }).subscribe({
      next: (donation) => {
        this.busy.set(false);
        this.follow(donation);
      },
      error: (error: unknown) => {
        this.busy.set(false);
        const failure = apiFailure(error);
        // Hors ligne, la demande a pu arriver : le prochain essai garde la même clé.
        if (failure.code !== 'OFFLINE') this.attempt = null;
        this.error.set(
          failure.message ??
            this.transloco.translate(failure.code === 'OFFLINE' ? 'auth.errors.offline' : 'auth.errors.generic'),
        );
      },
    });
  }

  retry(): void {
    this.attempt = null;
    this.donation.set(null);
    this.receipt.set(null);
    this.status.set('PENDING');
    this.go('summary');
  }

  private follow(donation: DonationOut): void {
    this.donation.set(donation);
    this.status.set(donation.status);
    this.slow.set(false);
    if (donation.status !== 'PENDING') {
      this.finish(donation);
      return;
    }
    this.go('waiting');
    this.polling?.unsubscribe();
    this.polling = pollStatus(() => this.dons.getDonationStatus({ donation_id: donation.id }))
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (current) => this.status.set(current.status),
        complete: () => {
          if (this.status() === 'PENDING') this.slow.set(true);
          else this.finish(donation);
        },
      });
  }

  private finish(donation: DonationOut): void {
    this.attempt = null;
    this.go('done');
    if (this.status() !== 'SUCCEEDED') return;
    this.dons
      .getDonationReceipt({ ref: donation.shortRef })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: (receipt) => this.receipt.set(receipt), error: () => undefined });
  }
}
