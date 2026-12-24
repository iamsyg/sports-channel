import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'esbuild';

const require = createRequire(import.meta.url);
const { QueryClient, QueryClientProvider } = require('@tanstack/react-query');
const { MemoryRouter } = require('react-router-dom');

const compiled = await build({
  entryPoints: ['src/pages/MatchesPage.tsx'],
  bundle: true,
  packages: 'external',
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  define: { 'import.meta.env': '{}' },
  write: false,
});
const compiledModule = { exports: {} };
new Function('require', 'module', 'exports', compiled.outputFiles[0].text)(
  require,
  compiledModule,
  compiledModule.exports,
);
const { MatchesPage } = compiledModule.exports;

function renderMatches(client) {
  return renderToStaticMarkup(
    createElement(
      QueryClientProvider,
      { client },
      createElement(MemoryRouter, null, createElement(MatchesPage)),
    ),
  );
}

function makeClient() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, retryOnMount: false, refetchOnMount: false } },
  });
}

test('renders an empty list', () => {
  const client = makeClient();
  client.setQueryData(['matches'], []);
  assert.match(renderMatches(client), /No matches available/);
});

test('renders an unavailable API state', () => {
  const client = makeClient();
  const query = client.getQueryCache().build(client, { queryKey: ['matches'] });
  query.setState({ status: 'error', error: new Error('Unavailable') });
  assert.match(renderMatches(client), /Unable to load matches/);
});

test('renders cards linked to match details', () => {
  const client = makeClient();
  client.setQueryData(
    ['matches'],
    [
      {
        id: 'demo-id',
        title: 'Demo T20',
        team_a: 'Alpha',
        team_b: 'Beta',
        status: 'live',
        overs_per_innings: 20,
        current_innings_number: 1,
      },
    ],
  );
  const html = renderMatches(client);
  assert.match(html, /Demo T20/);
  assert.match(html, /href="\/matches\/demo-id"/);
});
