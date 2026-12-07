import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { ApiService } from '@core/api/api.service';
import type { SourceProblem, SourcesStatus, SourceUpload } from '@core/models/models';
import { SourcesStore } from './sources.store';

const DEFAULT: SourcesStatus = {
  status: 'default',
  expires_in_seconds: null,
  set: null,
  source_set_id: 'default',
};
const set = (
  kind: 'example' | 'custom',
  warnings: SourceProblem[] = [],
  id = kind === 'example' ? 'example' : 'custom-aaaaaaaaaaaaaaaa',
): SourcesStatus => ({
  status: 'active',
  source_set_id: id,
  expires_in_seconds: 900,
  set: { kind, classes: 2, osm_selectors: 4, data_version: '2024', places: ['Roma'], warnings },
});
const problem = (file: SourceProblem['file'], message: string): SourceProblem => ({
  code: 'x',
  file,
  message,
  line: null,
});
const upload = { ontology: new File(['x'], 'o.ttl') } as unknown as SourceUpload;

describe('SourcesStore', () => {
  let api: {
    sourcesStatus: jest.Mock;
    uploadSources: jest.Mock;
    useExampleSources: jest.Mock;
    resetSources: jest.Mock;
  };
  let store: SourcesStore;

  beforeEach(() => {
    api = {
      sourcesStatus: jest.fn().mockResolvedValue(DEFAULT),
      uploadSources: jest.fn(),
      useExampleSources: jest.fn(),
      resetSources: jest.fn(),
    };
    TestBed.configureTestingModule({ providers: [{ provide: ApiService, useValue: api }] });
    store = TestBed.inject(SourcesStore);
  });

  it('without a known state the indicator says Predefinite', () => {
    expect(store.indicator()).toEqual({ label: 'Predefinite', kind: 'default' });
  });

  it('refresh reads the state from the backend', async () => {
    api.sourcesStatus.mockResolvedValue(set('custom'));
    await store.refresh();
    expect(store.indicator()).toEqual({ label: 'Personalizzate', kind: 'custom' });
  });

  it('refresh with the backend down leaves the indicator on the default, with no error', async () => {
    api.sourcesStatus.mockRejectedValue(new HttpErrorResponse({ status: 0 }));
    await store.refresh();
    expect(store.indicator().kind).toBe('default');
    expect(store.message()).toBeNull();
  });

  it('expired: indicator Scadute', async () => {
    api.sourcesStatus.mockResolvedValue({
      status: 'expired',
      expires_in_seconds: null,
      set: null,
      source_set_id: 'default',
    });
    await store.refresh();
    expect(store.indicator()).toEqual({ label: 'Scadute', kind: 'expired' });
  });

  it('useExample activates the example and signals the change', async () => {
    api.useExampleSources.mockResolvedValue(set('example'));
    expect(await store.useExample()).toBe(true);
    expect(store.indicator()).toEqual({ label: 'Esempio', kind: 'example' });
    expect(store.busy()).toBeNull();
  });

  it('reset goes back to the default', async () => {
    api.resetSources.mockResolvedValue(DEFAULT);
    expect(await store.reset()).toBe(true);
    expect(store.indicator().kind).toBe('default');
  });

  it('valid upload: active state and warnings of the set visible', async () => {
    const warning = problem('data', 'Colonna ignorata');
    api.uploadSources.mockResolvedValue(set('custom', [warning]));
    expect(await store.upload(upload)).toBe(true);
    expect(store.report()).toBeNull();
    expect(store.activeWarnings()).toEqual([warning]);
  });

  it('rejected upload (422): report with errors and warnings, no change', async () => {
    const err = problem('ontology', 'File non leggibile');
    const warn = problem('data', 'Riga vuota');
    api.uploadSources.mockRejectedValue(
      new HttpErrorResponse({
        status: 422,
        error: {
          detail: {
            error_code: 'invalid_sources',
            message: 'i file caricati non sono validi: correggi e riprova',
            errors: [err],
            warnings: [warn],
          },
        },
      }),
    );
    expect(await store.upload(upload)).toBe(false);
    expect(store.report()).toEqual({ errors: [err], warnings: [warn] });
    expect(store.message()).toBeNull();
    expect(store.busy()).toBeNull();
  });

  it('failed upload for another reason: backend message', async () => {
    api.uploadSources.mockRejectedValue(
      new HttpErrorResponse({
        status: 503,
        error: { detail: { error_code: 'upload_busy', message: 'troppi caricamenti' } },
      }),
    );
    expect(await store.upload(upload)).toBe(false);
    expect(store.message()).toBe('troppi caricamenti');
    expect(store.report()).toBeNull();
  });

  it('a new outcome clears the previous report and message', async () => {
    api.uploadSources.mockRejectedValue(new HttpErrorResponse({ status: 500 }));
    await store.upload(upload);
    expect(store.message()).not.toBeNull();
    api.useExampleSources.mockResolvedValue(set('example'));
    await store.useExample();
    expect(store.message()).toBeNull();
  });

  it('busy marks the operation in progress', async () => {
    let done!: (s: SourcesStatus) => void;
    api.resetSources.mockReturnValue(new Promise<SourcesStatus>((r) => (done = r)));
    const p = store.reset();
    expect(store.busy()).toBe('reset');
    done(DEFAULT);
    await p;
    expect(store.busy()).toBeNull();
  });

  it('open/close of the page', () => {
    store.openPage();
    expect(store.open()).toBe(true);
    store.closePage();
    expect(store.open()).toBe(false);
  });

  describe('revision (effective change of the active set)', () => {
    it('successful upload: always increments (they are new files)', async () => {
      api.uploadSources.mockResolvedValue(set('custom'));
      await store.upload(upload);
      api.uploadSources.mockResolvedValue(set('custom'));
      await store.upload(upload);
      expect(store.revision()).toBe(2);
    });

    it('rejected upload: does not increment', async () => {
      api.uploadSources.mockRejectedValue(new HttpErrorResponse({ status: 500 }));
      await store.upload(upload);
      expect(store.revision()).toBe(0);
    });

    it('example from default increments, example already active does not', async () => {
      api.useExampleSources.mockResolvedValue(set('example'));
      await store.useExample();
      expect(store.revision()).toBe(1);
      await store.useExample();
      expect(store.revision()).toBe(1);
    });

    it('reset from active sources increments, reset already at default does not', async () => {
      api.resetSources.mockResolvedValue(DEFAULT);
      await store.reset();
      expect(store.revision()).toBe(0);
      api.useExampleSources.mockResolvedValue(set('example'));
      await store.useExample();
      await store.reset();
      expect(store.revision()).toBe(2);
    });

    it('reset from expired increments (the results on screen were on the expired set)', async () => {
      store.markExpired();
      api.resetSources.mockResolvedValue(DEFAULT);
      await store.reset();
      expect(store.revision()).toBe(1);
    });
  });

  describe('setKey (identity of the active set, #463, #473)', () => {
    it('is the server identity: changes on example and on expiry back to default, not on a no-op refresh', async () => {
      expect(store.setKey()).toBe('default:0');
      api.useExampleSources.mockResolvedValue(set('example'));
      await store.useExample();
      expect(store.setKey()).toBe('example:0');
      api.sourcesStatus.mockResolvedValue(set('example'));
      await store.refresh();
      expect(store.setKey()).toBe('example:0');
      store.markExpired();
      expect(store.setKey()).toBe('default:0');
    });

    it('two different custom sets have different keys (the server id, not a local counter)', async () => {
      api.uploadSources.mockResolvedValue(set('custom', [], 'custom-1111111111111111'));
      await store.upload(upload);
      const first = store.setKey();
      api.uploadSources.mockResolvedValue(set('custom', [], 'custom-2222222222222222'));
      await store.upload(upload);
      expect(store.setKey()).not.toBe(first);
    });

    it('expired and default share the key: the step from one to the other reloads nothing', async () => {
      const initial = store.setKey();
      api.useExampleSources.mockResolvedValue(set('example'));
      await store.useExample();
      store.markExpired();
      const expired = store.setKey();
      api.resetSources.mockResolvedValue(DEFAULT);
      await store.reset();
      expect(expired).toBe(initial);
      expect(store.setKey()).toBe(initial);
    });

    it('markPoiTypesStale re-reads the status and changes the key even if the status does not (#467)', async () => {
      const before = store.setKey();
      await store.markPoiTypesStale();
      expect(api.sourcesStatus).toHaveBeenCalledTimes(1);
      expect(store.setKey()).not.toBe(before);
    });

    it('markPoiTypesStale with a changed status applies it and changes the key once, revision untouched', async () => {
      api.sourcesStatus.mockResolvedValue(set('custom'));
      const before = store.setKey();
      await store.markPoiTypesStale();
      expect(store.indicator().kind).toBe('custom');
      expect(store.setKey()).not.toBe(before);
      expect(store.setKey()).toBe('custom-aaaaaaaaaaaaaaaa:0');
      expect(store.revision()).toBe(0);
    });

    it('markPoiTypesStale with the backend down still invalidates the key', async () => {
      api.sourcesStatus.mockRejectedValue(new HttpErrorResponse({ status: 0 }));
      const before = store.setKey();
      await store.markPoiTypesStale();
      expect(store.setKey()).not.toBe(before);
    });

    it('markPoiTypesStale calls made while one is in flight are ignored', async () => {
      await Promise.all([store.markPoiTypesStale(), store.markPoiTypesStale()]);
      expect(api.sourcesStatus).toHaveBeenCalledTimes(1);
    });
  });

  describe('server identity change not made by the user (#473)', () => {
    async function knowCustom(): Promise<void> {
      api.sourcesStatus.mockResolvedValue(set('custom'));
      await store.refresh();
    }

    it('the first read is not a change', async () => {
      await knowCustom();
      expect(store.serverChanges()).toBe(0);
    });

    it('a refresh that finds another id signals one change and shows the real status', async () => {
      await knowCustom();
      api.sourcesStatus.mockResolvedValue(DEFAULT);
      await store.refresh();
      expect(store.serverChanges()).toBe(1);
      expect(store.indicator()).toEqual({ label: 'Predefinite', kind: 'default' });
      expect(store.revision()).toBe(0);
    });

    it('a refresh that finds the same id signals nothing', async () => {
      await knowCustom();
      await store.refresh();
      await store.refresh();
      expect(store.serverChanges()).toBe(0);
    });

    it('the server answering expired with the default id is a change too (silent expiry)', async () => {
      await knowCustom();
      api.sourcesStatus.mockResolvedValue({ ...DEFAULT, status: 'expired' });
      await store.refresh();
      expect(store.serverChanges()).toBe(1);
      expect(store.indicator().kind).toBe('expired');
    });

    it('actions of the user do not count as server changes (they have their own revision)', async () => {
      await knowCustom();
      api.resetSources.mockResolvedValue(DEFAULT);
      await store.reset();
      expect(store.serverChanges()).toBe(0);
      expect(store.revision()).toBe(1);
    });

    it('a 410 (markExpired) is not a server change either: the interceptor already shows it', async () => {
      await knowCustom();
      store.markExpired();
      expect(store.serverChanges()).toBe(0);
      expect(store.setKey()).toBe('default:0');
    });

    describe('noteSetId (identity carried by /poi-types)', () => {
      it('a different id clears the indicator at once, signals the change and re-reads /sources', async () => {
        await knowCustom();
        api.sourcesStatus.mockClear();
        api.sourcesStatus.mockResolvedValue(DEFAULT);
        store.noteSetId('default');
        expect(store.serverChanges()).toBe(1);
        expect(store.indicator().kind).toBe('default');
        expect(api.sourcesStatus).toHaveBeenCalledTimes(1);
        await Promise.resolve();
        await Promise.resolve();
        expect(store.serverChanges()).toBe(1);
        expect(store.setKey()).toBe('default:0');
      });

      it('the same id does nothing', async () => {
        await knowCustom();
        api.sourcesStatus.mockClear();
        store.noteSetId('custom-aaaaaaaaaaaaaaaa');
        expect(store.serverChanges()).toBe(0);
        expect(api.sourcesStatus).not.toHaveBeenCalled();
        expect(store.indicator().kind).toBe('custom');
      });

      it('before any id is known it only records it', () => {
        store.noteSetId('custom-aaaaaaaaaaaaaaaa');
        expect(store.serverChanges()).toBe(0);
        expect(store.setKey()).toBe('custom-aaaaaaaaaaaaaaaa:0');
      });
    });
  });

  it('markExpired brings the indicator to Scadute without calling the network', () => {
    store.markExpired();
    expect(store.indicator()).toEqual({ label: 'Scadute', kind: 'expired' });
    expect(api.sourcesStatus).not.toHaveBeenCalled();
  });

  it('opening the page re-reads the state from the backend', () => {
    store.openPage();
    expect(api.sourcesStatus).toHaveBeenCalledTimes(1);
  });

  describe('in-flight refresh does not overwrite a more recent state', () => {
    const deferred = () => {
      let resolve!: (s: SourcesStatus) => void;
      const promise = new Promise<SourcesStatus>((r) => (resolve = r));
      return { promise, resolve };
    };

    it('markExpired during a refresh: stays Scadute', async () => {
      const d = deferred();
      api.sourcesStatus.mockReturnValue(d.promise);
      const p = store.refresh();
      store.markExpired();
      d.resolve(DEFAULT);
      await p;
      expect(store.indicator().kind).toBe('expired');
    });

    it('upload during a refresh: the outcome of the upload wins', async () => {
      const d = deferred();
      api.sourcesStatus.mockReturnValue(d.promise);
      api.uploadSources.mockResolvedValue(set('custom'));
      const p = store.refresh();
      await store.upload(upload);
      d.resolve(DEFAULT);
      await p;
      expect(store.indicator().kind).toBe('custom');
    });

    it('example and reset during a refresh: the action wins', async () => {
      const d = deferred();
      api.sourcesStatus.mockReturnValue(d.promise);
      api.useExampleSources.mockResolvedValue(set('example'));
      const p = store.refresh();
      await store.useExample();
      d.resolve(DEFAULT);
      await p;
      expect(store.indicator().kind).toBe('example');

      const d2 = deferred();
      api.sourcesStatus.mockReturnValue(d2.promise);
      api.resetSources.mockResolvedValue(DEFAULT);
      const p2 = store.refresh();
      await store.reset();
      d2.resolve(set('custom'));
      await p2;
      expect(store.indicator().kind).toBe('default');
    });

    it('a refresh started during the action and concluded after it does not win', async () => {
      let finish!: (s: SourcesStatus) => void;
      api.useExampleSources.mockReturnValue(new Promise<SourcesStatus>((r) => (finish = r)));
      const run = store.useExample();
      const d = deferred();
      api.sourcesStatus.mockReturnValue(d.promise);
      const p = store.refresh();
      finish(set('example'));
      await run;
      d.resolve(DEFAULT);
      await p;
      expect(store.indicator().kind).toBe('example');
    });

    it('two close refreshes: the last one counts, even if it arrives first', async () => {
      const a = deferred();
      const b = deferred();
      api.sourcesStatus.mockReturnValueOnce(a.promise).mockReturnValueOnce(b.promise);
      const p1 = store.refresh();
      const p2 = store.refresh();
      b.resolve(set('custom'));
      await p2;
      a.resolve(DEFAULT);
      await p1;
      expect(store.indicator().kind).toBe('custom');
    });

    it('the initial read and openPage keep writing the state', async () => {
      api.sourcesStatus.mockResolvedValue(set('example'));
      await store.refresh();
      expect(store.indicator().kind).toBe('example');
      api.sourcesStatus.mockResolvedValue(set('custom'));
      store.openPage();
      await Promise.resolve();
      await Promise.resolve();
      expect(store.indicator().kind).toBe('custom');
    });
  });
});
