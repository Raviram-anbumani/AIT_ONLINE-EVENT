import { loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor';

let configured = false;

/**
 * Bind Monaco Editor to the locally bundled `monaco-editor` package so the
 * Proctored Coding Arena renders offline/sandboxed without external CDN requests.
 */
export function ensureLocalMonacoConfigured() {
  if (configured) return;
  loader.config({ monaco });
  configured = true;
}
