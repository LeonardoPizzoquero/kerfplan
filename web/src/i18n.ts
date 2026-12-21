/** Every user-facing string of the web app, in English and Brazilian Portuguese. */

export const LANGUAGES = ['en', 'pt-BR'] as const;
export type Language = (typeof LANGUAGES)[number];

const en = {
  tagline: 'Cutting lists for bars, tubes and profiles, with less scrap.',
  intro: 'Fill in the bars you have and the pieces you need. Runs in your browser; nothing is sent anywhere.',
  source: 'Source on GitHub',
  language: 'Language',
  examples: 'Try an example:',
  exampleMetalwork: 'gate and railing, with offcuts',
  exampleWoodwork: 'shelves',
  exampleAluminium: 'aluminium window frames',
  stockTitle: 'Bars in stock',
  stockHint: 'Leave the quantity empty for bars you can buy as needed.',
  piecesTitle: 'Pieces to cut',
  length: 'Length (mm)',
  quantity: 'Qty',
  label: 'Name',
  unlimited: '∞',
  addStock: 'Add a bar size',
  addPiece: 'Add a piece',
  remove: 'Remove row',
  kerf: 'Saw kerf (mm)',
  minLeftover: 'Keep leftovers from (mm)',
  minLeftoverHint: 'Shorter leftovers count as scrap.',
  calculate: 'Calculate plan',
  calculating: 'Calculating…',
  resultTitle: 'Cutting plan',
  emptyResult: 'Fill in the order and calculate: the plan appears here.',
  summary: '{bars} bars, and {efficiency} of the material ends up as pieces.',
  barsBySize: 'Bars by size',
  scrap: 'Scrap',
  reusable: 'Leftovers to keep',
  lostToSaw: 'Lost to the saw',
  provenMinimum: 'Proven minimum',
  optimal: 'No plan can use fewer bars than this one.',
  gap: 'At most {gap} bar(s) more than the best possible plan.',
  comparison: 'The usual method, First Fit Decreasing, needs {bars} bars for this order.',
  comparisonSame: 'The usual method, First Fit Decreasing, also needs {bars} bars here.',
  times: '{count}×',
  bar: 'bar of {length}',
  leftover: 'leftover {length}',
  keep: 'keep',
  legendScrap: 'scrap',
  legendKeep: 'leftover to keep',
  downloadCsv: 'Download CSV',
  print: 'Print cutting list',
  meters: '{value} m',
  csvHeader: 'count,stock,cuts_mm,leftover_mm,reusable',
  yes: 'yes',
  no: 'no',
  barAria: '{count} bar(s) of {stock} mm cut into {cuts}, leftover {leftover} mm',
  errorInvalidNumber: 'Check the highlighted fields: lengths and quantities are whole numbers above zero.',
  errorNoPieces: 'Add at least one piece to cut.',
  errorNoStock: 'Add at least one bar size.',
  errorPieceTooLong:
    'Piece {name} ({length} mm) is longer than every bar ({bar} mm). Add a longer bar or shorten the piece.',
  errorStockRanOut: 'The limited bars ran out before the order was complete. Add a bar size with no quantity.',
  errorInvalidPiece: 'Invalid piece: {length} mm × {qty}.',
  footerLibrary: 'Also a Python library, a command-line tool and an MCP server for AI agents:',
  footerBy: 'Made by',
  license: 'Open source under the MIT license.',
} as const;

export type MessageKey = keyof typeof en;

const ptBR: Record<MessageKey, string> = {
  tagline: 'Listas de corte para barras, tubos e perfis, com menos sucata.',
  intro: 'Informe as barras que você tem e as peças de que precisa. Roda no seu navegador; nada é enviado.',
  source: 'Código no GitHub',
  language: 'Idioma',
  examples: 'Experimente um exemplo:',
  exampleMetalwork: 'portão e guarda-corpo, com retalhos',
  exampleWoodwork: 'prateleiras',
  exampleAluminium: 'esquadrias de alumínio',
  stockTitle: 'Barras em estoque',
  stockHint: 'Deixe a quantidade vazia para barras que você compra conforme precisa.',
  piecesTitle: 'Peças a cortar',
  length: 'Comprimento (mm)',
  quantity: 'Qtd',
  label: 'Nome',
  unlimited: '∞',
  addStock: 'Adicionar tamanho de barra',
  addPiece: 'Adicionar peça',
  remove: 'Remover linha',
  kerf: 'Espessura da serra (mm)',
  minLeftover: 'Guardar sobras a partir de (mm)',
  minLeftoverHint: 'Sobras menores contam como sucata.',
  calculate: 'Calcular plano',
  calculating: 'Calculando…',
  resultTitle: 'Plano de corte',
  emptyResult: 'Preencha o pedido e calcule: o plano aparece aqui.',
  summary: '{bars} barras, e {efficiency} do material vira peça.',
  barsBySize: 'Barras por tamanho',
  scrap: 'Sucata',
  reusable: 'Sobras para guardar',
  lostToSaw: 'Perda na serra',
  provenMinimum: 'Mínimo comprovado',
  optimal: 'Nenhum plano usa menos barras que este.',
  gap: 'No máximo {gap} barra(s) a mais que o melhor plano possível.',
  comparison: 'O método usual, First Fit Decreasing, precisa de {bars} barras para este pedido.',
  comparisonSame: 'O método usual, First Fit Decreasing, também precisa de {bars} barras aqui.',
  times: '{count}×',
  bar: 'barra de {length}',
  leftover: 'sobra {length}',
  keep: 'guardar',
  legendScrap: 'sucata',
  legendKeep: 'sobra para guardar',
  downloadCsv: 'Baixar CSV',
  print: 'Imprimir lista de corte',
  meters: '{value} m',
  csvHeader: 'quantidade;barra;cortes_mm;sobra_mm;reaproveitar',
  yes: 'sim',
  no: 'nao',
  barAria: '{count} barra(s) de {stock} mm cortada(s) em {cuts}, sobra de {leftover} mm',
  errorInvalidNumber: 'Confira os campos destacados: comprimentos e quantidades são números inteiros maiores que zero.',
  errorNoPieces: 'Adicione pelo menos uma peça.',
  errorNoStock: 'Adicione pelo menos um tamanho de barra.',
  errorPieceTooLong:
    'A peça {name} ({length} mm) é maior que todas as barras ({bar} mm). Adicione uma barra maior ou encurte a peça.',
  errorStockRanOut:
    'As barras limitadas acabaram antes de completar o pedido. Adicione um tamanho de barra sem quantidade.',
  errorInvalidPiece: 'Peça inválida: {length} mm × {qty}.',
  footerLibrary:
    'Também é uma biblioteca Python, uma ferramenta de linha de comando e um servidor MCP para agentes de IA:',
  footerBy: 'Feito por',
  license: 'Código aberto sob a licença MIT.',
};

const MESSAGES: Record<Language, Record<MessageKey, string>> = { en, 'pt-BR': ptBR };

export interface Translator {
  language: Language;
  t: (key: MessageKey, values?: Record<string, string | number>) => string;
  number: (value: number, decimals?: number) => string;
  mm: (value: number) => string;
  percent: (value: number) => string;
  csvDelimiter: string;
}

export function translator(language: Language): Translator {
  const format = (value: number, decimals = 0): string =>
    new Intl.NumberFormat(language, { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value);
  return {
    language,
    t: (key, values = {}) =>
      MESSAGES[language][key].replace(/\{(\w+)\}/g, (match, name: string) =>
        name in values ? String(values[name]) : match,
      ),
    number: format,
    mm: (value) => `${format(value)} mm`,
    percent: (value) => `${format(value, 1)}%`,
    csvDelimiter: language === 'pt-BR' ? ';' : ',',
  };
}

/** The browser's first language: Portuguese if it starts with "pt", English otherwise. */
export function detectLanguage(preferred: readonly string[]): Language {
  return preferred[0]?.toLowerCase().startsWith('pt') ? 'pt-BR' : 'en';
}
