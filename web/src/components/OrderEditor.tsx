import type { Translator } from '../i18n';
import { type OrderForm, type PieceRow, type StockRow, newId } from '../order';

interface Props {
  form: OrderForm;
  invalid: ReadonlySet<string>;
  tr: Translator;
  onChange: (form: OrderForm) => void;
}

type RowField = 'length' | 'qty' | 'label';

export function OrderEditor({ form, invalid, tr, onChange }: Props) {
  const { t } = tr;

  const updateStock = (id: number, field: RowField, value: string) =>
    onChange({ ...form, stocks: form.stocks.map((row) => (row.id === id ? { ...row, [field]: value } : row)) });
  const updatePiece = (id: number, field: RowField, value: string) =>
    onChange({ ...form, pieces: form.pieces.map((row) => (row.id === id ? { ...row, [field]: value } : row)) });

  const field = (key: string) => (invalid.has(key) ? 'input invalid' : 'input');

  const stockRow = (row: StockRow, index: number) => (
    <tr key={row.id}>
      <td>
        <input
          className={field(`stock-${row.id}-length`)}
          inputMode="numeric"
          aria-label={`${t('length')} ${index + 1}`}
          value={row.length}
          onChange={(e) => updateStock(row.id, 'length', e.target.value)}
        />
      </td>
      <td>
        <input
          className={field(`stock-${row.id}-qty`)}
          inputMode="numeric"
          placeholder={t('unlimited')}
          aria-label={`${t('quantity')} ${index + 1}`}
          value={row.qty}
          onChange={(e) => updateStock(row.id, 'qty', e.target.value)}
        />
      </td>
      <td>
        <input
          className="input"
          aria-label={`${t('label')} ${index + 1}`}
          value={row.label}
          onChange={(e) => updateStock(row.id, 'label', e.target.value)}
        />
      </td>
      <td>
        <button
          type="button"
          className="icon-button"
          aria-label={`${t('remove')} ${index + 1}`}
          disabled={form.stocks.length === 1}
          onClick={() => onChange({ ...form, stocks: form.stocks.filter((r) => r.id !== row.id) })}
        >
          ×
        </button>
      </td>
    </tr>
  );

  const pieceRow = (row: PieceRow, index: number) => (
    <tr key={row.id}>
      <td>
        <input
          className={field(`piece-${row.id}-length`)}
          inputMode="numeric"
          aria-label={`${t('length')} ${index + 1}`}
          value={row.length}
          onChange={(e) => updatePiece(row.id, 'length', e.target.value)}
        />
      </td>
      <td>
        <input
          className={field(`piece-${row.id}-qty`)}
          inputMode="numeric"
          aria-label={`${t('quantity')} ${index + 1}`}
          value={row.qty}
          onChange={(e) => updatePiece(row.id, 'qty', e.target.value)}
        />
      </td>
      <td>
        <input
          className="input"
          aria-label={`${t('label')} ${index + 1}`}
          value={row.label}
          onChange={(e) => updatePiece(row.id, 'label', e.target.value)}
        />
      </td>
      <td>
        <button
          type="button"
          className="icon-button"
          aria-label={`${t('remove')} ${index + 1}`}
          disabled={form.pieces.length === 1}
          onClick={() => onChange({ ...form, pieces: form.pieces.filter((r) => r.id !== row.id) })}
        >
          ×
        </button>
      </td>
    </tr>
  );

  const header = (
    <thead>
      <tr>
        <th>{t('length')}</th>
        <th>{t('quantity')}</th>
        <th>{t('label')}</th>
        <th aria-hidden="true" />
      </tr>
    </thead>
  );

  return (
    <div className="editor">
      <fieldset>
        <legend>{t('stockTitle')}</legend>
        <p className="hint">{t('stockHint')}</p>
        <table className="rows" aria-label={t('stockTitle')}>
          {header}
          <tbody>{form.stocks.map(stockRow)}</tbody>
        </table>
        <button
          type="button"
          className="link-button"
          onClick={() =>
            onChange({ ...form, stocks: [...form.stocks, { id: newId(), length: '', qty: '', label: '' }] })
          }
        >
          + {t('addStock')}
        </button>
      </fieldset>

      <fieldset>
        <legend>{t('piecesTitle')}</legend>
        <table className="rows" aria-label={t('piecesTitle')}>
          {header}
          <tbody>{form.pieces.map(pieceRow)}</tbody>
        </table>
        <button
          type="button"
          className="link-button"
          onClick={() =>
            onChange({ ...form, pieces: [...form.pieces, { id: newId(), length: '', qty: '', label: '' }] })
          }
        >
          + {t('addPiece')}
        </button>
      </fieldset>

      <div className="settings">
        <label>
          {t('kerf')}
          <input
            className={field('kerf')}
            inputMode="numeric"
            value={form.kerf}
            onChange={(e) => onChange({ ...form, kerf: e.target.value })}
          />
        </label>
        <label>
          {t('minLeftover')}
          <input
            className={field('minLeftover')}
            inputMode="numeric"
            value={form.minLeftover}
            onChange={(e) => onChange({ ...form, minLeftover: e.target.value })}
          />
        </label>
      </div>
      <p className="hint">{t('minLeftoverHint')}</p>
    </div>
  );
}
