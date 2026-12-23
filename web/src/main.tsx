import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import '@fontsource/barlow/latin-400.css';
import '@fontsource/barlow/latin-500.css';
import '@fontsource/barlow-condensed/latin-600.css';
import '@fontsource/barlow-condensed/latin-700.css';

import App from './App.tsx';
import './index.css';
import { countVisits } from './visits.ts';

const root = document.getElementById('root');
if (!root) throw new Error('missing #root element');

countVisits();
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
