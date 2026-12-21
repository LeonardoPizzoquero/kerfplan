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
});
