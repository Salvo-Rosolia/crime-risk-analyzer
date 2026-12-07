import type { IstatPoi, IstatRow } from '@core/models/models';

/**
 * ISTAT fixtures shared between `ui-helpers.spec.ts` and `detail-panel.component.spec.ts` (#346,
 * after /code-review): before, there were two almost identical copies of the same convenience row.
 * `istatRow` has default values above the O8 threshold (`offences`/`rate`/`italy_rate` all
 * at 100, so the default weight is 1), overridable field by field; `istatPoi` assembles the
 * `frame` (default "TOT", no links) and the `rows` passed.
 *
 * Specs only: the file lives under `core/testing/`, excluded from `tsconfig.app.json` so it
 * never enters the `ng build` graph (it is in any case reachable from the `tsconfig.spec.json`
 * program only transitively, via the imports from the `*.spec.ts`).
 */
export function istatRow(
  item: string,
  hazards: string[],
  overrides: Partial<IstatRow> = {},
): IstatRow {
  return {
    place_code: '058091',
    place_name: 'Comune di Roma',
    place_short: 'Roma',
    place_type: 'municipality',
    item,
    item_label: item,
    year: 2024,
    comparison_year: 2014,
    offences: 100,
    comparison_offences: 100,
    rate: 100,
    rate_below_threshold: false,
    italy_rate: 100,
    italy_rate_below_threshold: false,
    change_pct: 0,
    no_change_reason: null,
    break_2016: false,
    links: hazards.map((h) => ({
      hazard: h,
      hazard_label_it: h,
      match_kind: 'broader' as const,
    })),
    ...overrides,
  };
}

export function istatPoi(...rows: IstatRow[]): IstatPoi {
  return { frame: istatRow('TOT', []), rows };
}
