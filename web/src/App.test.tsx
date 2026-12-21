import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import App from './App';

// jsdom has no Web Worker, so the app solves inline: same code path as the worker's handler.

beforeEach(() => {
  localStorage.setItem('kerfplan-language', 'en');
});

describe('App', () => {
  it('solves the first example on load and draws every pattern', async () => {
    render(<App />);
    const plan = await screen.findByRole('region', { name: 'Cutting plan' });
    expect(within(plan).getByText(/bars, and .* of the material ends up as pieces/)).toBeInTheDocument();
    expect(within(plan).getAllByRole('img').length).toBeGreaterThan(0);
    expect(within(plan).getAllByRole('img')[0]).toHaveAccessibleName(/bar\(s\) of .* mm cut into/);
  });

  it('switches to Portuguese and remembers the choice', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    await user.click(screen.getByRole('button', { name: 'PT' }));
    expect(await screen.findByRole('region', { name: 'Plano de corte' })).toBeInTheDocument();
    expect(localStorage.getItem('kerfplan-language')).toBe('pt-BR');
    expect(document.documentElement.lang).toBe('pt-BR');
  });

  it('reports the optimum for a single unlimited bar size', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'shelves' }));
    const plan = await screen.findByRole('region', { name: 'Cutting plan' });
    expect(await within(plan).findByText('Proven minimum')).toBeInTheDocument();
    expect(within(plan).getByText(/First Fit Decreasing/)).toBeInTheDocument();
  });

  it('shows the saving over First Fit Decreasing in the aluminium example', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'aluminium window frames' }));
    const plan = await screen.findByRole('region', { name: 'Cutting plan' });
    expect(await within(plan).findByText(/needs 6 bars for this order/)).toBeInTheDocument();
    expect(within(plan).getByText('No plan can use fewer bars than this one.')).toBeInTheDocument();
  });

  it('highlights invalid fields instead of solving', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    const pieces = screen.getByRole('table', { name: 'Pieces to cut' });
    const firstLength = within(pieces).getByRole('textbox', { name: 'Length (mm) 1' });
    await user.clear(firstLength);
    await user.type(firstLength, 'abc');
    await user.click(screen.getByRole('button', { name: 'Calculate plan' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Check the highlighted fields');
    expect(firstLength).toHaveClass('invalid');
  });

  it('explains when a piece is longer than every bar', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    const pieces = screen.getByRole('table', { name: 'Pieces to cut' });
    const firstLength = within(pieces).getByRole('textbox', { name: 'Length (mm) 1' });
    await user.clear(firstLength);
    await user.type(firstLength, '7000');
    await user.click(screen.getByRole('button', { name: 'Calculate plan' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('(7000 mm) is longer than every bar (6000 mm)');
  });

  it('switches to sheets, solves an example and draws every layout', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    await user.click(screen.getByRole('button', { name: 'Sheets' }));
    expect(screen.getByRole('button', { name: 'Sheets' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('table', { name: 'Panels to cut' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'plywood shelving' }));
    const plan = await screen.findByRole('region', { name: 'Cutting plan' });
    expect(
      await within(plan).findByText('5 sheets of 2440×1220 mm, and 85.0% of the material ends up as panels.'),
    ).toBeInTheDocument();
    expect(within(plan).getByText('No plan can use fewer sheets than this one.')).toBeInTheDocument();
    expect(within(plan).getByText(/Shelf packing, .* needs 6 sheets for this order/)).toBeInTheDocument();
    const drawings = within(plan).getAllByRole('img');
    expect(drawings.length).toBeGreaterThan(0);
    expect(drawings[0]).toHaveAccessibleName(/^3 sheet\(s\) of 2440×1220 mm with A 1180×350 ×6/);
  });

  it('says 1 sheet in the singular, in Portuguese too', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    await user.click(screen.getByRole('button', { name: 'PT' }));
    await user.click(screen.getByRole('button', { name: 'Chapas' }));
    await screen.findByText(/do material vira peça/);
    const panels = screen.getByRole('table', { name: 'Peças a cortar' });
    for (const button of within(panels)
      .getAllByRole('button', { name: /Remover linha [2-9]/ })
      .reverse()) {
      await user.click(button);
    }
    const qty = within(panels).getByRole('textbox', { name: 'Qtd 1' });
    await user.clear(qty);
    await user.type(qty, '1');
    await user.click(screen.getByRole('button', { name: 'Calcular plano' }));
    expect(await screen.findByText(/^1 chapa de 2750×1850 mm, e .* do material vira peça\.$/)).toBeInTheDocument();
  });

  it('explains when a panel is bigger than the sheet', async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole('region', { name: 'Cutting plan' });
    await user.click(screen.getByRole('button', { name: 'Sheets' }));
    await screen.findByText(/of the material ends up as panels/);
    const width = screen.getByRole('textbox', { name: 'Width (mm) 1' });
    await user.clear(width);
    await user.type(width, '3000');
    await user.click(screen.getByRole('button', { name: 'Calculate plan' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Panel A does not fit in the usable area of the sheet (2730 × 1830 mm)',
    );
  });
});
