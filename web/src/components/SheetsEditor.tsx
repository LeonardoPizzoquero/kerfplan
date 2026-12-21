import type { Translator } from '../i18n';
import { type PanelRow, type SheetsForm, emptyPanelRow } from '../order';

interface Props {
  form: SheetsForm;
  invalid: ReadonlySet<string>;
  tr: Translator;
  onChange: (form: SheetsForm) => void;
}

type TextField = 'width' | 'height' | 'qty' | 'label';

/** The sheets order: sheet size, the panels to cut, saw kerf and edge trim. */
export function SheetsEditor({ form, invalid, tr, onChange }: Props) {
  const { t } = tr;
  const field = (key: string) => (invalid.has(key) ? 'input invalid' : 'input');
  const update = (id: number, change: Partial<PanelRow>) =>
    onChange({ ...form, panels: form.panels.map((row) => (row.id === id ? { ...row, ...change } : row)) });

  const textCell = (row: PanelRow, index: number, name: TextField, label: string, numeric: boolean) => (
    <td>
      <input
        className={numeric ? field(`panel-${row.id}-${name}`) : 'input'}
        inputMode={numeric ? 'numeric' : undefined}
        aria-label={`${label} ${index + 1}`}
        value={row[name]}
        onChange={(e) => update(row.id, { [name]: e.target.value })}
      />
    </td>
  );

  return (
    <div className="editor">
      <fieldset>
        <legend>{t('sheetTitle')}</legend>
        <p className="hint">{t('sheetHint')}</p>
        <div className="settings">
          <label>
            {t('sheetWidth')}
            <input
              className={field('sheetWidth')}
              inputMode="numeric"
              value={form.width}
              onChange={(e) => onChange({ ...form, width: e.target.value })}
            />
          </label>
          <label>
            {t('sheetHeight')}
            <input
              className={field('sheetHeight')}
              inputMode="numeric"
              value={form.height}
              onChange={(e) => onChange({ ...form, height: e.target.value })}
            />
          </label>
        </div>
      </fieldset>

      <fieldset>
        <legend>{t('panelsTitle')}</legend>
        <p className="hint">{t('panelsHint')}</p>
        <table className="rows panel-rows" aria-label={t('panelsTitle')}>
          <thead>
            <tr>
              <th>{t('panelWidth')}</th>
              <th>{t('panelHeight')}</th>
              <th>{t('quantity')}</th>
              <th>{t('label')}</th>
              <th>{t('grain')}</th>
              <th aria-hidden="true" />
            </tr>
          </thead>
          <tbody>
            {form.panels.map((row, index) => (
              <tr key={row.id}>
                {textCell(row, index, 'width', t('sheetWidth'), true)}
                {textCell(row, index, 'height', t('sheetHeight'), true)}
                {textCell(row, index, 'qty', t('quantity'), true)}
                {textCell(row, index, 'label', t('label'), false)}
                <td className="grain-cell">
                  <input
                    type="checkbox"
                    className="grain"
                    aria-label={`${t('grainAria')} ${index + 1}`}
                    checked={row.grain}
                    onChange={(e) => update(row.id, { grain: e.target.checked })}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className="icon-button"
                    aria-label={`${t('remove')} ${index + 1}`}
                    disabled={form.panels.length === 1}
                    onClick={() => onChange({ ...form, panels: form.panels.filter((r) => r.id !== row.id) })}
                  >
                    ×
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <button
          type="button"
          className="link-button"
          onClick={() => onChange({ ...form, panels: [...form.panels, emptyPanelRow()] })}
        >
          + {t('addPanel')}
        </button>
      </fieldset>

      <div className="settings">
        <label>
          {t('kerf')}
          <input
            className={field('sheetKerf')}
            inputMode="numeric"
            value={form.kerf}
            onChange={(e) => onChange({ ...form, kerf: e.target.value })}
          />
        </label>
        <label>
          {t('trim')}
          <input
            className={field('trim')}
            inputMode="numeric"
            value={form.trim}
            onChange={(e) => onChange({ ...form, trim: e.target.value })}
          />
        </label>
      </div>
      <p className="hint">{t('trimHint')}</p>
    </div>
  );
}
