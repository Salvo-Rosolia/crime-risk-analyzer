import { expect, test } from '@playwright/test';
import { mockApi } from './support/mocking';
import { S } from './support/selectors';
import { drawSearchCircle } from './support/map';
import analyzeFixture from './fixtures/analyze.happy.json';
import type {
  AnalyzeResponse,
  IstatPoi,
  ZoneNarrativeResponse,
} from '../src/app/core/models/models';

/**
 * Inline ISTAT indicator in the ONTOLOGIA prose (#365): the model's text cites the risk in
 * words, the numbers are computed by the app from the POI's data and shown right after the first mention.
 */
const row = {
  place_code: '058091',
  place_name: 'Comune di Roma',
  place_short: 'Roma',
  place_type: 'municipality' as const,
  item: 'PICKPOCKET',
  item_label: 'borseggi',
  year: 2024,
  comparison_year: 2014,
  offences: 5000,
  comparison_offences: 4000,
  rate: 180.5,
  rate_below_threshold: false,
  italy_rate: 90.2,
  italy_rate_below_threshold: false,
  change_pct: 25,
  no_change_reason: null,
  break_2016: false,
  links: [
    {
      hazard: 'borseggioTuristi',
      hazard_label_it: 'Borseggio turisti',
      match_kind: 'exact' as const,
    },
  ],
};
const istat: IstatPoi = { frame: { ...row, item: 'TOT', links: [] }, rows: [row] };

const base = analyzeFixture as unknown as AnalyzeResponse;
const fastAnalyze: AnalyzeResponse = {
  ...base,
  poi: base.poi.map((p) => (p.id === '1' ? { ...p, istat } : p)),
  narrative: null,
  narrative_sources: { overview: '', ontology: '', context: '', speculative: '' },
};
const zoneNarrative: ZoneNarrativeResponse = {
  narrative: 'x',
  narrative_sources: {
    overview: 'Sintesi.',
    ontology:
      'Presso il Colosseo pesa il **“borseggio turisti”**, che secondo i dati ISTAT del Comune di Roma ha un tasso più alto di quello italiano.',
    context: 'Contesto.',
    speculative: '',
  },
  tokens_input: 1,
  tokens_output: 1,
  latency_ms: 1,
  repro: { temperature: 0, seed: 0, prompt_hash: 'h' },
  fallback: false,
  llm_used: 'test',
};

test('inline ISTAT: the indicator appears after the first mention in the ONTOLOGIA tab and not in the others', async ({
  page,
}) => {
  await mockApi(page, { analyze: fastAnalyze, zoneNarrative });
  await page.goto('/');
  await drawSearchCircle(page);
  await S.submitButton(page).click();

  const ontology = page.locator('#cra-narr-panel-ONTOLOGIA');
  const indicator = ontology.locator('.cra-narr-istat');
  await expect(indicator).toHaveCount(1);
  await expect(indicator).toContainText(
    'ISTAT · Comune di Roma 2024 · borseggi: 180,5 ogni 100.000 ab. (Italia 90,2)',
  );
  await expect(indicator).toContainText('+25% dal 2014');
  await expect(ontology.locator('.cra-narr-istat-note')).toBeVisible();
  // markdown rendered without visible asterisks, indicator after the closing of the bold
  await expect(ontology.locator('.cra-narr-prose')).not.toContainText('*');
  await expect(ontology.locator('.cra-narr-prose strong')).toHaveCount(1);

  await page.getByRole('tab', { name: 'CONTESTO' }).click();
  await expect(page.locator('.cra-narr-istat')).toHaveCount(1); // only the (hidden) one of ONTOLOGIA
  await expect(page.locator('#cra-narr-panel-CONTESTO .cra-narr-istat')).toHaveCount(0);
});

test('inline ISTAT (#512): the indicator is one box that stays inside the paragraph and the panel', async ({
  page,
}) => {
  await mockApi(page, { analyze: fastAnalyze, zoneNarrative });
  await page.goto('/');
  await drawSearchCircle(page);
  await S.submitButton(page).click();

  const ontology = page.locator('#cra-narr-panel-ONTOLOGIA');
  const indicator = ontology.locator('.cra-narr-istat');
  await expect(indicator).toBeVisible();

  const geometry = await page.evaluate(() => {
    const box = document.querySelector('#cra-narr-panel-ONTOLOGIA .cra-narr-istat')!;
    const paragraph = box.closest('.cra-narr-prose')!;
    const body = document.querySelector('.cra-narr-body')!;
    return {
      fragments: box.getClientRects().length,
      boxRight: box.getBoundingClientRect().right,
      paragraphRight: paragraph.getBoundingClientRect().right,
      scrollWidth: body.scrollWidth,
      clientWidth: body.clientWidth,
    };
  });
  expect(geometry.fragments, 'one box, not line fragments').toBe(1);
  expect(geometry.boxRight).toBeLessThanOrEqual(geometry.paragraphRight + 0.5);
  expect(geometry.scrollWidth, 'no horizontal overflow').toBeLessThanOrEqual(geometry.clientWidth);
});
