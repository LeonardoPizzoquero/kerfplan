import { describe, expect, it } from 'vitest';

import { detectLanguage, translator } from './i18n';

describe('i18n', () => {
  it('fills placeholders and leaves unknown ones visible', () => {
    const { t } = translator('en');
    expect(t('gap', { gap: 2 })).toBe('At most 2 bar(s) more than the best possible plan.');
    expect(t('gap')).toContain('{gap}');
  });

  it('formats numbers per language', () => {
    expect(translator('pt-BR').mm(12345)).toBe('12.345 mm');
    expect(translator('en').mm(12345)).toBe('12,345 mm');
    expect(translator('pt-BR').percent(95.62)).toBe('95,6%');
  });

  it("follows the browser's first language", () => {
    expect(detectLanguage(['pt-BR', 'en'])).toBe('pt-BR');
    expect(detectLanguage(['pt'])).toBe('pt-BR');
    expect(detectLanguage(['en-US', 'pt-BR'])).toBe('en');
    expect(detectLanguage([])).toBe('en');
  });
});
