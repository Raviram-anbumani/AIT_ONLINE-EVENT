import Parser from 'web-tree-sitter';

export const SYNTAX_MARKER_OWNER = 'syntax-checker';
const MAX_MARKERS = 25;

const TREE_SITTER_LANG_MAP = {
  c: 'c',
  cpp: 'cpp',
  java: 'java',
  python3: 'python',
  python: 'python',
};

let parserInitPromise = null;
let sharedParser = null;
const languagePromises = new Map();

function getWasmBaseUrl() {
  const base = import.meta.env?.BASE_URL || '/';
  return base.endsWith('/') ? base : `${base}/`;
}

async function ensureParser() {
  if (sharedParser) return sharedParser;
  if (!parserInitPromise) {
    const baseUrl = getWasmBaseUrl();
    parserInitPromise = Parser.init({
      locateFile: (scriptName) => `${baseUrl}tree-sitter/${scriptName}`,
    })
      .then(() => {
        sharedParser = new Parser();
        return sharedParser;
      })
      .catch((err) => {
        parserInitPromise = null;
        sharedParser = null;
        throw err;
      });
  }
  return parserInitPromise;
}

async function loadGrammar(grammarKey) {
  if (!languagePromises.has(grammarKey)) {
    const baseUrl = getWasmBaseUrl();
    const url = `${baseUrl}tree-sitter/tree-sitter-${grammarKey}.wasm`;
    const promise = ensureParser()
      .then(() => Parser.Language.load(url))
      .catch((err) => {
        languagePromises.delete(grammarKey);
        throw err;
      });
    languagePromises.set(grammarKey, promise);
  }
  return languagePromises.get(grammarKey);
}

function formatErrorMessage(node) {
  if (node.isMissing) {
    const missingType = String(node.type || '').trim();
    if (!missingType) return 'Missing expected token';
    return `Missing '${missingType}'`;
  }
  const raw = String(node.text || '')
    .replace(/\s+/g, ' ')
    .trim();
  const snippet = raw.length > 24 ? `${raw.slice(0, 24)}...` : raw;
  return snippet ? `Syntax error near '${snippet}'` : 'Syntax error';
}

function nodeToMarker(node, monaco, model) {
  const lineCount = model?.getLineCount?.() ?? Number.MAX_SAFE_INTEGER;
  const startLineNumber = Math.min(Math.max(1, node.startPosition.row + 1), lineCount);
  const endLineNumber = Math.min(
    Math.max(startLineNumber, node.endPosition.row + 1),
    lineCount
  );

  const startMaxCol = model?.getLineMaxColumn?.(startLineNumber) ?? node.startPosition.column + 2;
  const endMaxCol = model?.getLineMaxColumn?.(endLineNumber) ?? node.endPosition.column + 2;

  let startColumn = Math.max(1, node.startPosition.column + 1);
  let endColumn = Math.max(1, node.endPosition.column + 1);

  // Ensure zero-width nodes (such as missing ';') still render a visible red squiggle.
  if (node.isMissing || (startLineNumber === endLineNumber && endColumn <= startColumn)) {
    if (startColumn >= startMaxCol && startColumn > 1) {
      startColumn = startMaxCol - 1;
      endColumn = startMaxCol;
    } else {
      endColumn = Math.min(Math.max(startColumn + 1, endColumn), startMaxCol);
    }
  } else {
    startColumn = Math.min(startColumn, startMaxCol);
    endColumn = Math.min(endColumn, endMaxCol);
    if (startLineNumber === endLineNumber && endColumn <= startColumn) {
      endColumn = startColumn;
    }
  }

  return {
    severity: monaco.MarkerSeverity.Error,
    message: formatErrorMessage(node),
    startLineNumber,
    startColumn,
    endLineNumber,
    endColumn,
  };
}

function collectMarkers(rootNode, monaco, model) {
  const markers = [];
  if (!rootNode || !rootNode.hasError) return markers;

  const stack = [rootNode];
  while (stack.length > 0 && markers.length < MAX_MARKERS) {
    const node = stack.pop();
    if (!node) continue;

    if (node.isMissing || node.type === 'ERROR') {
      markers.push(nodeToMarker(node, monaco, model));
      continue;
    }

    if (node.hasError) {
      // Push children in reverse order so markers appear top-to-bottom.
      for (let i = node.childCount - 1; i >= 0; i -= 1) {
        const child = node.child(i);
        if (child && (child.hasError || child.isMissing || child.type === 'ERROR')) {
          stack.push(child);
        }
      }
    }
  }

  return markers;
}

export function clearSyntaxMarkers(monaco, model) {
  if (!monaco || !model || model.isDisposed?.()) return;
  try {
    monaco.editor.setModelMarkers(model, SYNTAX_MARKER_OWNER, []);
  } catch {
    // Ignore disposed model cleanup errors
  }
}

export function isTreeSitterLanguage(languageId) {
  const key = String(languageId || '').toLowerCase();
  return Object.prototype.hasOwnProperty.call(TREE_SITTER_LANG_MAP, key);
}

/**
 * Parse the active editor code with Tree-sitter WASM and apply Monaco red squiggle
 * markers for C, C++, Java, and Python 3. JavaScript relies on Monaco's built-in
 * diagnostics. Fails silently if WASM cannot be loaded.
 */
export async function applySyntaxDiagnostics({
  monaco,
  model,
  languageId,
  code,
  isStale,
}) {
  if (!monaco || !model || model.isDisposed?.()) return;

  const langKey = String(languageId || '').toLowerCase();
  const grammarKey = TREE_SITTER_LANG_MAP[langKey];

  // JavaScript uses Monaco's built-in syntax diagnostics.
  if (!grammarKey) {
    clearSyntaxMarkers(monaco, model);
    return;
  }

  const source = typeof code === 'string' ? code : '';
  if (!source.trim()) {
    clearSyntaxMarkers(monaco, model);
    return;
  }

  let tree = null;
  try {
    const parser = await ensureParser();
    const grammar = await loadGrammar(grammarKey);
    if (isStale?.() || model.isDisposed?.()) return;

    parser.setLanguage(grammar);
    tree = parser.parse(source);
    if (isStale?.() || model.isDisposed?.()) return;

    const markers = collectMarkers(tree.rootNode, monaco, model);
    monaco.editor.setModelMarkers(model, SYNTAX_MARKER_OWNER, markers);
  } catch {
    // Graceful fallback: never crash or block coding if a WASM grammar fails to load.
    clearSyntaxMarkers(monaco, model);
  } finally {
    try {
      tree?.delete?.();
    } catch {
      // Ignore Tree-sitter tree disposal errors
    }
  }
}
