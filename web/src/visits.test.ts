import { afterEach, describe, expect, it } from 'vitest';

import { countVisits } from './visits.ts';

const scripts = () => document.head.querySelectorAll('script[src*="googletagmanager"]');

describe('countVisits', () => {
  afterEach(() => scripts().forEach((script) => script.remove()));

  it.each(['localhost', 'example.com', 'leonardopizzoquero.dev.example.com'])('stays silent on %s', (host) => {
    expect(countVisits(host)).toBe(false);
    expect(scripts()).toHaveLength(0);
  });

  it("counts on the author's site", () => {
    expect(countVisits('kerfplan.leonardopizzoquero.dev')).toBe(true);
    expect(scripts()).toHaveLength(1);
  });
});
