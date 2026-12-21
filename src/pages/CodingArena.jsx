import Editor from '@monaco-editor/react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Code2,
  History,
  Lightbulb,
  Lock,
  LogOut,
  Maximize2,
  PauseCircle,
  Save,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { InstructionsModal } from '../components/arena/InstructionsModal';
import { ensureLocalMonacoConfigured } from '../components/arena/monacoSetup';
import {
  applySyntaxDiagnostics,
  clearSyntaxMarkers,
  isTreeSitterLanguage,
} from '../components/arena/syntaxDiagnostics';
import { MarkdownContent } from '../components/common/MarkdownContent';
import { ArenaStatusBadge, DifficultyBadge } from '../components/common/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useChallenges } from '../context/ChallengeContext';
import { apiRequest } from '../services/apiClient';
import {
  ARENA_CONSENT_STATEMENT,
  CODING_ASSESSMENT_RULES,
  MAX_ARENA_EXITS,
  formatDurationClock,
  formatProctoringEventLabel,
  getLanguageMeta,
  SUPPORTED_LANGUAGES,
} from '../utils/arenaConstants';
import { formatISTTimeString } from '../utils/dates';
import { calculateCodingActiveTimeBonus, getMatchingCodingTimeTier } from '../utils/scoring';

async function tryLockEscapeKey() {
  try {
    if (typeof navigator !== 'undefined' && navigator.keyboard?.lock) {
      try {
        await navigator.keyboard.lock(['Escape', 'F11']);
      } catch {
        await navigator.keyboard.lock(['Escape']);
      }
      return true;
    }
  } catch {
    // Keyboard Lock API may be unavailable or denied outside fullscreen / Chromium
  }
  return false;
}

function tryUnlockEscapeKey() {
  try {
    if (typeof navigator !== 'undefined' && navigator.keyboard?.unlock) {
      navigator.keyboard.unlock();
    }
  } catch {
    // Ignore unlock cleanup errors
  }
}

async function tryRequestFullscreen() {
  const el = document.documentElement;
  if (!el) return false;
  if (document.fullscreenElement) {
    await tryLockEscapeKey();
    return true;
  }
  try {
    if (el.requestFullscreen) {
      await el.requestFullscreen();
      const granted = Boolean(document.fullscreenElement);
      if (granted) await tryLockEscapeKey();
      return granted;
    }
    if (el.webkitRequestFullscreen) {
      await el.webkitRequestFullscreen();
      await tryLockEscapeKey();
      return true;
    }
    if (el.mozRequestFullScreen) {
      await el.mozRequestFullScreen();
      return true;
    }
    if (el.msRequestFullscreen) {
      await el.msRequestFullscreen();
      return true;
    }
  } catch {
    return false;
  }
  const granted = Boolean(document.fullscreenElement);
  if (granted) await tryLockEscapeKey();
  return granted;
}

async function tryExitFullscreen() {
  tryUnlockEscapeKey();
  if (!document.fullscreenElement) return;
  try {
    if (document.exitFullscreen) {
      await document.exitFullscreen();
    } else if (document.webkitExitFullscreen) {
      await document.webkitExitFullscreen();
    }
  } catch {
    // Ignore browser errors when exiting fullscreen programmatically
  }
}

function buildRestrictionNotice(type, customMessage = '') {
  switch (type) {
    case 'MANUAL_EXIT':
      return {
        type,
        title: 'Exit Requested',
        message:
          customMessage ||
          'You chose to exit the coding arena. Your active coding timer is paused until you decide below.',
        detectedAt: new Date().toISOString(),
      };
    case 'FULLSCREEN_EXIT':
      return {
        type,
        title: 'Fullscreen Mode Interrupted',
        message:
          customMessage ||
          'Attempting to exit fullscreen pauses your active coding timer. Choose Continue Coding to restore fullscreen without losing an attempt, or Exit and Consume Attempt to leave.',
        detectedAt: new Date().toISOString(),
      };
    case 'TAB_HIDDEN':
      return {
        type,
        title: 'Tab Switch / Minimize Detected',
        message:
          customMessage ||
          'Switching tabs or minimizing the browser paused your active coding timer and logged this interruption.',
        detectedAt: new Date().toISOString(),
      };
    case 'WINDOW_BLUR':
      return {
        type,
        title: 'Window Focus Lost',
        message:
          customMessage ||
          'Focus left the coding arena window (for example via Alt+Tab or switching applications). Your timer is paused until you confirm below.',
        detectedAt: new Date().toISOString(),
      };
    case 'NAVIGATION_ATTEMPT':
      return {
        type,
        title: 'Navigation / Reload Attempt Blocked',
        message:
          customMessage ||
          'Browser navigation, refresh, and tab-close shortcuts are restricted during the coding arena. Confirm below to stay or exit.',
        detectedAt: new Date().toISOString(),
      };
    default:
      return {
        type: 'FULLSCREEN_REQUIRED',
        title: 'Fullscreen Mode Required',
        message:
          customMessage ||
          'Your coding arena session is paused until active fullscreen mode is restored.',
        detectedAt: new Date().toISOString(),
      };
  }
}

export default function CodingArena() {
  ensureLocalMonacoConfigured();

  const { challengeId: paramChallengeId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const {
    todayProblem,
    scoringConfig,
    fetchArenaOverview,
    acceptArenaRules,
    enterArenaFullscreen,
    saveArenaDraft,
    recordArenaEvent,
    exitArenaSession,
    submitArenaCode,
    refreshData,
  } = useChallenges();

  const targetChallengeId = paramChallengeId || todayProblem?.id || '';

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [overview, setOverview] = useState(null);
  const [activeSession, setActiveSession] = useState(null);

  const [showInstructions, setShowInstructions] = useState(false);
  const [consentSubmitting, setConsentSubmitting] = useState(false);
  const [consentError, setConsentError] = useState('');

  // IDE State
  const [selectedLang, setSelectedLang] = useState('python3');
  const [draftsByLang, setDraftsByLang] = useState({});
  const [saveState, setSaveState] = useState('saved'); // 'saved' | 'saving' | 'unsaved' | 'error'
  const [rightTab, setRightTab] = useState('editor'); // 'editor' | 'versions' | 'telemetry'
  const [showHint, setShowHint] = useState(false);

  // Fullscreen & Proctoring State
  const [isFullscreen, setIsFullscreen] = useState(Boolean(document.fullscreenElement));
  const [isTabVisible, setIsTabVisible] = useState(document.visibilityState === 'visible');
  const [isWindowFocused, setIsWindowFocused] = useState(
    typeof document !== 'undefined' ? document.hasFocus() : true
  );
  const [restrictionViolation, setRestrictionViolation] = useState(null);
  const [resumingSession, setResumingSession] = useState(false);
  const [activeSeconds, setActiveSeconds] = useState(0);
  const [exitModalSeconds, setExitModalSeconds] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const totalTimeSeconds = activeSeconds + exitModalSeconds;

  // Action Modals & Locks
  const [exitModalOpen, setExitModalOpen] = useState(false);
  const [exitActionError, setExitActionError] = useState('');
  const [submitConfirmOpen, setSubmitConfirmOpen] = useState(false);
  const [exitingSession, setExitingSession] = useState(false);
  const [submittingCode, setSubmittingCode] = useState(false);

  // Resizable Split Pane (desktop)
  const [leftPanePct, setLeftPanePct] = useState(44);
  const draggingSplitRef = useRef(false);

  // Mutable refs for event listeners without stale closures
  const intentionalExitRef = useRef(false);
  const resumingFullscreenRef = useRef(false);
  const sessionRef = useRef(null);
  const draftsRef = useRef({});
  const langRef = useRef('python3');
  const restrictionRef = useRef(null);
  const exitModalOpenRef = useRef(false);
  const autosaveTimerRef = useRef(null);
  const blurCheckTimerRef = useRef(null);
  const beforeUnloadStayTimerRef = useRef(null);
  const pendingExitActionRef = useRef(null);
  const lastEventAtByTypeRef = useRef({});
  const exitIdempotencyKeyRef = useRef(null);
  const submitIdempotencyKeyRef = useRef(null);
  const editorContainerRef = useRef(null);
  const editorRef = useRef(null);
  const monacoRef = useRef(null);
  const syntaxTimerRef = useRef(null);
  const syntaxRunIdRef = useRef(0);
  const lastClipboardToastRef = useRef(0);
  const monacoDisposablesRef = useRef([]);
  const [editorMounted, setEditorMounted] = useState(false);

  const notifyClipboardBlocked = useCallback((actionLabel = 'Copy, cut, paste, and drag-and-drop') => {
    const nowTs = Date.now();
    if (nowTs - lastClipboardToastRef.current < 1800) return;
    lastClipboardToastRef.current = nowTs;
    toast.warning(`${actionLabel} is disabled inside the Proctored Coding Arena editor.`);
  }, []);

  const blockClipboardDomEvent = useCallback(
    (e, label = 'Copy/paste/drag-and-drop') => {
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) {
        e.dataTransfer.dropEffect = 'none';
      }
      notifyClipboardBlocked(label);
    },
    [notifyClipboardBlocked]
  );

  // Capture-phase DOM protection on Monaco Editor wrapper strictly inside Coding Arena
  useEffect(() => {
    const container = editorContainerRef.current;
    if (!container) return undefined;

    const onClipboardCapture = (e) => {
      blockClipboardDomEvent(e, 'Clipboard actions');
    };
    const onDragDropCapture = (e) => {
      blockClipboardDomEvent(e, 'Drag-and-drop');
    };
    const onContextCapture = (e) => {
      e.preventDefault();
      e.stopPropagation();
    };
    const onBeforeInputCapture = (e) => {
      const blockedTypes = new Set([
        'insertFromPaste',
        'insertFromPasteAsQuotation',
        'insertFromDrop',
        'deleteByCut',
      ]);
      if (blockedTypes.has(e.inputType)) {
        e.preventDefault();
        e.stopPropagation();
        notifyClipboardBlocked('Paste / Cut / Drop');
      }
    };

    container.addEventListener('copy', onClipboardCapture, true);
    container.addEventListener('cut', onClipboardCapture, true);
    container.addEventListener('paste', onClipboardCapture, true);
    container.addEventListener('dragstart', onDragDropCapture, true);
    container.addEventListener('dragenter', onDragDropCapture, true);
    container.addEventListener('dragover', onDragDropCapture, true);
    container.addEventListener('drop', onDragDropCapture, true);
    container.addEventListener('contextmenu', onContextCapture, true);
    container.addEventListener('beforeinput', onBeforeInputCapture, true);

    return () => {
      container.removeEventListener('copy', onClipboardCapture, true);
      container.removeEventListener('cut', onClipboardCapture, true);
      container.removeEventListener('paste', onClipboardCapture, true);
      container.removeEventListener('dragstart', onDragDropCapture, true);
      container.removeEventListener('dragenter', onDragDropCapture, true);
      container.removeEventListener('dragover', onDragDropCapture, true);
      container.removeEventListener('drop', onDragDropCapture, true);
      container.removeEventListener('contextmenu', onContextCapture, true);
      container.removeEventListener('beforeinput', onBeforeInputCapture, true);
    };
  }, [blockClipboardDomEvent, notifyClipboardBlocked, rightTab, activeSession?.id]);

  useEffect(() => {
    return () => {
      for (const d of monacoDisposablesRef.current) {
        try {
          d?.dispose?.();
        } catch {
          // ignore
        }
      }
      monacoDisposablesRef.current = [];
    };
  }, []);

  const handleEditorMount = useCallback(
    (editor, monaco) => {
      editorRef.current = editor;
      monacoRef.current = monaco;
      setEditorMounted(true);

      // Keep Monaco's built-in syntax diagnostics active for JavaScript (without noisy semantic checks).
      try {
        monaco.languages?.typescript?.javascriptDefaults?.setDiagnosticsOptions?.({
          noSemanticValidation: true,
          noSyntaxValidation: false,
        });
      } catch {
        // Ignore if TS worker defaults are unavailable
      }
      for (const d of monacoDisposablesRef.current) {
        try {
          d?.dispose?.();
        } catch {
          // ignore
        }
      }
      monacoDisposablesRef.current = [];

      const noopBlocked = () => {
        notifyClipboardBlocked('Copy, cut, and paste');
      };
      const blockPalette = () => {
        notifyClipboardBlocked('Editor command palette');
      };

      try {
        editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyC, noopBlocked);
        editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyV, noopBlocked);
        editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyX, noopBlocked);
        editor.addCommand(monaco.KeyMod.Shift | monaco.KeyCode.Insert, noopBlocked);
        editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Insert, noopBlocked);
        editor.addCommand(monaco.KeyMod.Shift | monaco.KeyCode.Delete, noopBlocked);
        editor.addCommand(monaco.KeyCode.F1, blockPalette);
        editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyMod.Shift | monaco.KeyCode.KeyP, blockPalette);
      } catch {
        // Ignore keybinding override errors
      }

      const origTrigger = editor.trigger?.bind(editor);
      if (origTrigger) {
        const blockedActions = new Set([
          'editor.action.clipboardCopyAction',
          'editor.action.clipboardCutAction',
          'editor.action.clipboardPasteAction',
          'editor.action.clipboardCopyWithSyntaxHighlightingAction',
          'copy',
          'cut',
          'paste',
        ]);
        editor.trigger = (source, handlerId, payload) => {
          if (blockedActions.has(handlerId)) {
            notifyClipboardBlocked('Clipboard commands');
            return undefined;
          }
          return origTrigger(source, handlerId, payload);
        };
      }

      const keyDisp = editor.onKeyDown((e) => {
        const hasMod = Boolean(e.ctrlKey || e.metaKey);
        const keyLower = (e.browserEvent?.key || '').toLowerCase();
        const isClipboardKey =
          (hasMod && (keyLower === 'c' || keyLower === 'v' || keyLower === 'x' || keyLower === 'insert')) ||
          (e.shiftKey && (keyLower === 'insert' || keyLower === 'delete'));
        if (isClipboardKey) {
          e.preventDefault();
          e.stopPropagation();
          notifyClipboardBlocked('Keyboard copy/cut/paste shortcuts');
        }
      });

      const pasteDisp = editor.onDidPaste?.(() => {
        notifyClipboardBlocked('Paste');
      });

      const ctxDisp = editor.onContextMenu?.((e) => {
        e?.event?.preventDefault?.();
        e?.event?.stopPropagation?.();
      });

      monacoDisposablesRef.current = [keyDisp, pasteDisp, ctxDisp].filter(Boolean);
    },
    [notifyClipboardBlocked]
  );

  // Debounced client-side syntax diagnostics (Tree-sitter WASM for C/C++/Java/Python 3; Monaco built-in for JS).
  const currentEditorCode = draftsByLang[selectedLang] ?? '';
  useEffect(() => {
    if (!editorMounted) return undefined;
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    const model = editor?.getModel?.();
    if (!monaco || !model || model.isDisposed?.()) return undefined;

    if (syntaxTimerRef.current) {
      clearTimeout(syntaxTimerRef.current);
      syntaxTimerRef.current = null;
    }

    const runId = ++syntaxRunIdRef.current;

    if (!isTreeSitterLanguage(selectedLang)) {
      clearSyntaxMarkers(monaco, model);
      return undefined;
    }

    // Clear stale markers immediately on language switch while parsing new grammar.
    syntaxTimerRef.current = setTimeout(() => {
      syntaxTimerRef.current = null;
      applySyntaxDiagnostics({
        monaco,
        model,
        languageId: selectedLang,
        code: currentEditorCode,
        isStale: () => runId !== syntaxRunIdRef.current,
      });
    }, 300);

    return () => {
      if (syntaxTimerRef.current) {
        clearTimeout(syntaxTimerRef.current);
        syntaxTimerRef.current = null;
      }
      syntaxRunIdRef.current += 1;
    };
  }, [editorMounted, selectedLang, currentEditorCode]);

  // Clear old syntax markers immediately when switching languages before the 300ms debounce fires.
  useEffect(() => {
    if (!editorMounted) return;
    const model = editorRef.current?.getModel?.();
    clearSyntaxMarkers(monacoRef.current, model);
  }, [editorMounted, selectedLang]);

  useEffect(() => {
    sessionRef.current = activeSession;
    draftsRef.current = draftsByLang;
    langRef.current = selectedLang;
    restrictionRef.current = restrictionViolation;
    exitModalOpenRef.current = exitModalOpen;
  }, [activeSession, draftsByLang, selectedLang, restrictionViolation, exitModalOpen]);

  const isSessionTerminal = Boolean(
    !activeSession ||
      ['EXITED_UNSUCCESSFUL', 'COMPLETED_ACCEPTED', 'ATTEMPTS_EXHAUSTED'].includes(
        activeSession.status
      )
  );
  const isArenaGuarded = Boolean(
    activeSession?.rules_accepted && !isSessionTerminal && !showInstructions
  );
  const isArenaLocked = Boolean(
    isArenaGuarded &&
      (restrictionViolation || exitModalOpen || !isFullscreen || !isTabVisible || !isWindowFocused)
  );

  const ensureExitIdempotencyKey = useCallback(() => {
    if (!exitIdempotencyKeyRef.current) {
      exitIdempotencyKeyRef.current =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `exit-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    }
    return exitIdempotencyKeyRef.current;
  }, []);

  const syncTimersFromSession = useCallback((sess) => {
    if (!sess) return;
    const cumActive = Number(
      sess.accumulated_active_seconds_all_sessions ?? sess.active_duration_seconds ?? 0
    );
    const cumExit = Number(
      sess.accumulated_exit_modal_seconds_all_sessions ?? sess.away_duration_seconds ?? 0
    );
    const cumTotal = Number(
      sess.accumulated_total_time_seconds_all_sessions ?? cumActive + cumExit
    );
    setActiveSeconds(cumActive);
    setExitModalSeconds(cumExit);
    setElapsedSeconds(cumTotal);
  }, []);

  const openExitConfirmationModal = useCallback(() => {
    const s = sessionRef.current;
    if (!s || intentionalExitRef.current) return;
    ensureExitIdempotencyKey();
    setExitActionError('');
    setRestrictionViolation(
      (prev) =>
        prev ||
        buildRestrictionNotice(
          'MANUAL_EXIT',
          'You chose Exit Coding Arena. Your active coding timer is paused until you confirm or continue.'
        )
    );
    setExitModalOpen(true);

    const nowTs = Date.now();
    const lastSent = lastEventAtByTypeRef.current.TIMER_PAUSED || 0;
    if (nowTs - lastSent >= 800) {
      lastEventAtByTypeRef.current.TIMER_PAUSED = nowTs;
      recordArenaEvent(s.id, {
        eventType: 'TIMER_PAUSED',
        isFullscreen: Boolean(document.fullscreenElement),
        isVisible: document.visibilityState === 'visible',
        metadata: { source: 'exit_button_clicked' },
      }).then((res) => {
        if (res.ok && res.session) {
          setActiveSession(res.session);
          syncTimersFromSession(res.session);
        }
      });
    }
  }, [ensureExitIdempotencyKey, recordArenaEvent, syncTimersFromSession]);

  const triggerRestrictionViolation = useCallback(
    async (eventType, customMessage = '', metadata = null) => {
      const s = sessionRef.current;
      if (!s || !s.rules_accepted || intentionalExitRef.current) return;

      ensureExitIdempotencyKey();
      setExitActionError('');
      setExitModalOpen(true);
      setRestrictionViolation((prev) => {
        const nextNotice = buildRestrictionNotice(eventType, customMessage);
        return prev && prev.type === eventType && !customMessage ? prev : nextNotice;
      });

      const nowTs = Date.now();
      const lastSent = lastEventAtByTypeRef.current[eventType] || 0;
      if (nowTs - lastSent < 1200) return;
      lastEventAtByTypeRef.current[eventType] = nowTs;

      const res = await recordArenaEvent(s.id, {
        eventType,
        isFullscreen: Boolean(document.fullscreenElement),
        isVisible: document.visibilityState === 'visible',
        metadata,
      });
      if (res.ok && res.session) {
        setActiveSession(res.session);
        syncTimersFromSession(res.session);
      }
    },
    [ensureExitIdempotencyKey, recordArenaEvent, syncTimersFromSession]
  );

  const hydrateFromOverview = useCallback(
    (ov) => {
      if (!ov) return;
      setOverview(ov);
      const sess = ov.active_session || null;
      setActiveSession(sess);

      const langs = ov.supported_languages || SUPPORTED_LANGUAGES;
      const defaultLang = sess?.current_language || langs[0]?.id || 'python3';
      setSelectedLang(defaultLang);

      const nextDrafts = {};
      for (const l of langs) {
        const savedDraft = sess?.drafts?.[l.id];
        nextDrafts[l.id] =
          typeof savedDraft === 'string' && savedDraft.length > 0
            ? savedDraft
            : l.starter_code || getLanguageMeta(l.id).defaultTemplate;
      }
      setDraftsByLang(nextDrafts);

      if (sess) {
        syncTimersFromSession(sess);
        setShowInstructions(!sess.rules_accepted);

        const fsNow = Boolean(document.fullscreenElement);
        const visNow = document.visibilityState === 'visible';
        const focNow = typeof document !== 'undefined' ? document.hasFocus() : true;
        setIsFullscreen(fsNow);
        setIsTabVisible(visNow);
        setIsWindowFocused(focNow);

        const isCleanPostSubmitPause = sess.status === 'PAUSED' && Boolean(sess.ended_at);
        if (
          sess.rules_accepted &&
          (!fsNow || !visNow || !focNow || (sess.status === 'PAUSED' && !isCleanPostSubmitPause))
        ) {
          ensureExitIdempotencyKey();
          setExitActionError('');
          setRestrictionViolation(
            buildRestrictionNotice(
              !visNow ? 'TAB_HIDDEN' : !focNow ? 'WINDOW_BLUR' : 'FULLSCREEN_REQUIRED',
              sess.status === 'PAUSED' && fsNow
                ? 'Your coding session was paused. Choose Continue Coding to resume or Exit and Consume Attempt to leave.'
                : ''
            )
          );
          setExitModalOpen(true);
        } else if (
          sess.rules_accepted &&
          fsNow &&
          visNow &&
          focNow &&
          (sess.status === 'READY' || isCleanPostSubmitPause)
        ) {
          // Immediately transition READY or cleanly-submitted PAUSED -> ACTIVE without counting outside wait time
          enterArenaFullscreen(sess.id).then((fsRes) => {
            if (fsRes.ok && fsRes.session) {
              setActiveSession(fsRes.session);
              syncTimersFromSession(fsRes.session);
            }
          });
          setRestrictionViolation(null);
          setExitModalOpen(false);
          setExitActionError('');
        } else if (sess.rules_accepted && fsNow && visNow && focNow && sess.status === 'ACTIVE') {
          setRestrictionViolation(null);
          setExitModalOpen(false);
          setExitActionError('');
        }
      } else {
        const cumActive = Number(ov.accumulated_active_seconds || 0);
        const cumExit = Number(ov.accumulated_exit_modal_seconds || 0);
        const cumTotal = Number(ov.accumulated_total_time_seconds ?? cumActive + cumExit);
        setActiveSeconds(cumActive);
        setExitModalSeconds(cumExit);
        setElapsedSeconds(cumTotal);
        setShowInstructions(Boolean(ov.can_start_or_resume));
        setRestrictionViolation(null);
        setExitModalOpen(false);
        setExitActionError('');
      }
    },
    [ensureExitIdempotencyKey, enterArenaFullscreen, syncTimersFromSession]
  );

  const loadOverview = useCallback(async () => {
    if (!targetChallengeId) {
      setLoading(false);
      setLoadError('No active challenge selected for Coding Arena.');
      return;
    }
    setLoading(true);
    setLoadError('');
    const res = await fetchArenaOverview(targetChallengeId);
    setLoading(false);
    if (!res.ok || !res.data) {
      setLoadError(res.error || 'Unable to open Coding Arena.');
      return;
    }
    hydrateFromOverview(res.data);
  }, [targetChallengeId, fetchArenaOverview, hydrateFromOverview]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  // Split-pane drag handlers
  useEffect(() => {
    const onMove = (e) => {
      if (!draggingSplitRef.current) return;
      const pct = Math.min(68, Math.max(28, (e.clientX / window.innerWidth) * 100));
      setLeftPanePct(pct);
    };
    const onUp = () => {
      draggingSplitRef.current = false;
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, []);

  // Local 1-second timer tick + 25s backend heartbeat while session open
  useEffect(() => {
    if (!activeSession || !activeSession.rules_accepted) return;
    if (
      ['EXITED_UNSUCCESSFUL', 'COMPLETED_ACCEPTED', 'ATTEMPTS_EXHAUSTED'].includes(
        activeSession.status
      )
    ) {
      return;
    }

    const tick = setInterval(() => {
      const s = sessionRef.current;
      if (!s || !s.rules_accepted) return;
      const isStrictlyActive = Boolean(
        s.status === 'ACTIVE' &&
          document.fullscreenElement &&
          document.visibilityState === 'visible' &&
          document.hasFocus() &&
          !restrictionRef.current &&
          !exitModalOpenRef.current
      );
      if (isStrictlyActive) {
        setActiveSeconds((prev) => prev + 1);
        setElapsedSeconds((prev) => prev + 1);
      } else if (s.status === 'PAUSED') {
        setExitModalSeconds((prev) => prev + 1);
        setElapsedSeconds((prev) => prev + 1);
      }
    }, 1000);

    const heartbeat = setInterval(() => {
      const s = sessionRef.current;
      if (!s) return;
      const isStrictlyActive = Boolean(
        document.fullscreenElement &&
          document.visibilityState === 'visible' &&
          document.hasFocus() &&
          !restrictionRef.current &&
          !exitModalOpenRef.current
      );
      recordArenaEvent(s.id, {
        eventType: 'HEARTBEAT',
        isFullscreen: isStrictlyActive,
        isVisible: document.visibilityState === 'visible',
      }).then((res) => {
        if (res.ok && res.session) {
          setActiveSession(res.session);
          syncTimersFromSession(res.session);
        }
      });
    }, 25000);

    return () => {
      clearInterval(tick);
      clearInterval(heartbeat);
    };
  }, [activeSession, recordArenaEvent, syncTimersFromSession]);

  // Router-level blocker: intercepts React Router <Link>, navigate(), and Browser Back/Forward BEFORE route change
  const shouldBlockRouterNavigation = useCallback(
    ({ currentLocation, nextLocation }) => {
      const s = sessionRef.current;
      const terminal =
        !s ||
        !s.rules_accepted ||
        ['EXITED_UNSUCCESSFUL', 'COMPLETED_ACCEPTED', 'ATTEMPTS_EXHAUSTED'].includes(s.status);
      if (!s || terminal || showInstructions || intentionalExitRef.current) {
        return false;
      }
      return (
        currentLocation.pathname !== nextLocation.pathname ||
        currentLocation.search !== nextLocation.search ||
        currentLocation.hash !== nextLocation.hash
      );
    },
    [showInstructions]
  );

  const blocker = useBlocker(shouldBlockRouterNavigation);
  const blockerRef = useRef(blocker);
  useEffect(() => {
    blockerRef.current = blocker;
  }, [blocker]);

  useEffect(() => {
    if (blocker.state !== 'blocked') return;
    const nextLoc = blocker.location;
    const targetPath = nextLoc
      ? `${nextLoc.pathname || ''}${nextLoc.search || ''}${nextLoc.hash || ''}`
      : '/today';
    pendingExitActionRef.current = {
      type: 'router_blocker',
      targetPath,
    };
    triggerRestrictionViolation(
      'NAVIGATION_ATTEMPT',
      'Navigation or browser Back/Forward was intercepted before leaving the Coding Arena. Confirm below to continue coding or exit and consume one attempt.',
      { source: 'router_blocker', target: targetPath }
    );
  }, [blocker.state, blocker.location, triggerRestrictionViolation]);

  // Strict Browser Fullscreen, Tab Switch, Window Blur, Navigation Links & Shortcut Protection
  useEffect(() => {
    if (!isArenaGuarded || !activeSession?.id) return undefined;

    if (document.fullscreenElement) {
      tryLockEscapeKey();
    }

    const handleFullscreenChange = async () => {
      const nowFull = Boolean(document.fullscreenElement);
      setIsFullscreen(nowFull);
      if (nowFull) {
        tryLockEscapeKey();
      } else {
        tryUnlockEscapeKey();
      }
      const s = sessionRef.current;
      if (!s || intentionalExitRef.current) return;

      if (!nowFull && !resumingFullscreenRef.current) {
        await triggerRestrictionViolation(
          'FULLSCREEN_EXIT',
          'Browser exited fullscreen mode (for example via the browser fullscreen control or Escape). Your coding timer is paused; choose Continue Coding to restore fullscreen or Exit and Consume Attempt to leave.'
        );
      }
    };

    const handleVisibilityChange = async () => {
      const visible = document.visibilityState === 'visible';
      setIsTabVisible(visible);
      const s = sessionRef.current;
      if (!s || intentionalExitRef.current) return;

      if (!visible) {
        await triggerRestrictionViolation(
          'TAB_HIDDEN',
          'Tab switch or minimized window detected. Your active timer is paused until you explicitly confirm below.'
        );
      } else {
        // Never auto-resume on tab return: log return and keep confirmation dialog locked
        const res = await recordArenaEvent(s.id, {
          eventType: 'TAB_VISIBLE',
          isFullscreen: Boolean(document.fullscreenElement),
          isVisible: true,
        });
        if (res.ok && res.session) setActiveSession(res.session);
      }
    };

    const handleWindowBlur = () => {
      const s = sessionRef.current;
      if (!s || intentionalExitRef.current || resumingFullscreenRef.current) return;
      if (blurCheckTimerRef.current) clearTimeout(blurCheckTimerRef.current);
      // Wait briefly so intra-document focus moves (e.g. language <select> or editor dialog) are not misclassified
      blurCheckTimerRef.current = setTimeout(() => {
        blurCheckTimerRef.current = null;
        if (intentionalExitRef.current || resumingFullscreenRef.current) return;
        if (!document.hasFocus()) {
          setIsWindowFocused(false);
          triggerRestrictionViolation(
            'WINDOW_BLUR',
            'Window focus lost (such as switching windows, Alt+Tab, or opening another application). Your active timer is paused until you confirm below.'
          );
        }
      }, 50);
    };

    const handleWindowFocus = async () => {
      if (blurCheckTimerRef.current) {
        clearTimeout(blurCheckTimerRef.current);
        blurCheckTimerRef.current = null;
      }
      setIsWindowFocused(true);
      const s = sessionRef.current;
      if (!s || intentionalExitRef.current) return;

      // Never auto-resume on focus return: keep confirmation modal locked until student chooses
      if (restrictionRef.current || exitModalOpenRef.current) {
        const res = await recordArenaEvent(s.id, {
          eventType: 'WINDOW_FOCUS',
          isFullscreen: Boolean(document.fullscreenElement),
          isVisible: document.visibilityState === 'visible',
        });
        if (res.ok && res.session) setActiveSession(res.session);
      }
    };

    const handleDocumentLinkClickCapture = (e) => {
      if (intentionalExitRef.current) return;
      const anchor = e.target?.closest?.('a[href]');
      if (!anchor) return;
      const rawHref = anchor.getAttribute('href') || '';
      const targetAttr = anchor.getAttribute('target') || '';
      e.preventDefault();
      e.stopPropagation();

      if (rawHref.startsWith('/')) {
        pendingExitActionRef.current = { type: 'internal_path', path: rawHref };
      } else if (rawHref) {
        pendingExitActionRef.current = { type: 'external_href', href: rawHref, target: targetAttr };
      }

      triggerRestrictionViolation(
        'NAVIGATION_ATTEMPT',
        'Clicking a navigation link while coding requires exit confirmation first.',
        { source: 'link_click', href: rawHref }
      );
    };

    const handleGlobalContextMenuCapture = (e) => {
      e.preventDefault();
      e.stopPropagation();
    };

    const handleGlobalKeyDownCapture = (e) => {
      if (intentionalExitRef.current) return;
      const key = e.key || '';
      const lower = key.toLowerCase();
      const mod = Boolean(e.ctrlKey || e.metaKey);

      if (lower === 'escape') {
        e.preventDefault();
        e.stopPropagation();
        if (!exitModalOpenRef.current) {
          triggerRestrictionViolation(
            'FULLSCREEN_EXIT',
            'You pressed Escape while in the coding arena. Leaving requires explicit confirmation below.',
            { source: 'escape_key' }
          );
        }
        return;
      }

      const isReloadKey =
        lower === 'f5' || key === 'BrowserRefresh' || (mod && lower === 'r');
      const isBackKey = key === 'BrowserBack' || (e.altKey && lower === 'arrowleft');
      const isForwardKey = key === 'BrowserForward' || (e.altKey && lower === 'arrowright');

      const isNavOrExitShortcut =
        isReloadKey ||
        isBackKey ||
        isForwardKey ||
        lower === 'f11' ||
        key === 'BrowserHome' ||
        (e.altKey && (lower === 'home' || lower === 'd')) ||
        (mod && (lower === 'l' || lower === 't' || lower === 'w' || lower === 'n' || lower === 'h' || lower === 'j'));

      const targetTag = e.target?.tagName || '';
      const isEditableTarget =
        targetTag === 'INPUT' ||
        targetTag === 'TEXTAREA' ||
        targetTag === 'SELECT' ||
        Boolean(e.target?.isContentEditable) ||
        Boolean(e.target?.closest?.('.monaco-editor'));

      const isBackspaceNav = lower === 'backspace' && !isEditableTarget;

      if (isNavOrExitShortcut || isBackspaceNav) {
        e.preventDefault();
        e.stopPropagation();
        if (isReloadKey) {
          pendingExitActionRef.current = { type: 'reload' };
        } else if (isBackKey || isBackspaceNav) {
          pendingExitActionRef.current = { type: 'history_delta', delta: -1 };
        } else if (isForwardKey) {
          pendingExitActionRef.current = { type: 'history_delta', delta: 1 };
        }
        triggerRestrictionViolation(
          'NAVIGATION_ATTEMPT',
          `Navigation / reload action (${key || 'shortcut'}) was intercepted before leaving. Confirm below to continue coding or exit and consume one attempt.`,
          {
            source: 'keyboard_shortcut',
            key,
            ctrl: Boolean(e.ctrlKey),
            meta: Boolean(e.metaKey),
            alt: Boolean(e.altKey),
            shift: Boolean(e.shiftKey),
          }
        );
        return;
      }

      const isBlockedBrowserTool =
        lower === 'f12' ||
        (mod && e.shiftKey && (lower === 'i' || lower === 'j' || lower === 'c' || lower === 'k')) ||
        (mod && (lower === 'u' || lower === 's' || lower === 'p'));

      if (isBlockedBrowserTool) {
        e.preventDefault();
        e.stopPropagation();
        notifyClipboardBlocked('Browser developer, save, and print shortcuts');
      }
    };

    const persistPauseOnUnload = () => {
      if (beforeUnloadStayTimerRef.current) {
        clearTimeout(beforeUnloadStayTimerRef.current);
        beforeUnloadStayTimerRef.current = null;
      }
      const s = sessionRef.current;
      const curLang = langRef.current;
      if (!s || intentionalExitRef.current) return;
      if (curLang) {
        apiRequest(`/student/arena/sessions/${s.id}/draft`, {
          scope: 'student',
          method: 'PUT',
          body: {
            language: curLang,
            source_code: draftsRef.current[curLang] || '',
            active_language: true,
          },
          keepalive: true,
        }).catch(() => {});
      }
      apiRequest(`/student/arena/sessions/${s.id}/events`, {
        scope: 'student',
        method: 'POST',
        body: {
          event_type: 'TIMER_PAUSED',
          is_fullscreen: false,
          is_visible: false,
          metadata: { source: 'page_unload_or_refresh' },
        },
        keepalive: true,
      }).catch(() => {});
    };

    const handleBeforeUnload = (e) => {
      if (intentionalExitRef.current) return;
      persistPauseOnUnload();
      if (beforeUnloadStayTimerRef.current) {
        clearTimeout(beforeUnloadStayTimerRef.current);
      }
      // Show in-app Exit Confirmation immediately if user cancels the browser's native Leave dialog and stays
      beforeUnloadStayTimerRef.current = setTimeout(() => {
        beforeUnloadStayTimerRef.current = null;
        if (!intentionalExitRef.current && sessionRef.current) {
          triggerRestrictionViolation(
            'NAVIGATION_ATTEMPT',
            'Browser refresh or tab-close attempt paused your active coding timer. Choose Continue Coding to resume or Exit and Consume Attempt to leave.',
            { source: 'beforeunload_stay' }
          );
        }
      }, 150);
      e.preventDefault();
      e.returnValue = '';
    };

    document.addEventListener('fullscreenchange', handleFullscreenChange);
    document.addEventListener('visibilitychange', handleVisibilityChange);
    document.addEventListener('click', handleDocumentLinkClickCapture, true);
    document.addEventListener('contextmenu', handleGlobalContextMenuCapture, true);
    window.addEventListener('blur', handleWindowBlur);
    window.addEventListener('focus', handleWindowFocus);
    window.addEventListener('keydown', handleGlobalKeyDownCapture, true);
    window.addEventListener('beforeunload', handleBeforeUnload);
    window.addEventListener('pagehide', persistPauseOnUnload);

    return () => {
      tryUnlockEscapeKey();
      if (blurCheckTimerRef.current) {
        clearTimeout(blurCheckTimerRef.current);
        blurCheckTimerRef.current = null;
      }
      if (beforeUnloadStayTimerRef.current) {
        clearTimeout(beforeUnloadStayTimerRef.current);
        beforeUnloadStayTimerRef.current = null;
      }
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      document.removeEventListener('click', handleDocumentLinkClickCapture, true);
      document.removeEventListener('contextmenu', handleGlobalContextMenuCapture, true);
      window.removeEventListener('blur', handleWindowBlur);
      window.removeEventListener('focus', handleWindowFocus);
      window.removeEventListener('keydown', handleGlobalKeyDownCapture, true);
      window.removeEventListener('beforeunload', handleBeforeUnload);
      window.removeEventListener('pagehide', persistPauseOnUnload);
    };
  }, [
    isArenaGuarded,
    activeSession?.id,
    notifyClipboardBlocked,
    recordArenaEvent,
    triggerRestrictionViolation,
  ]);

  const flushDraft = useCallback(
    async (langToSave, codeToSave, activeLanguage = true) => {
      const s = sessionRef.current;
      if (!s) return;
      setSaveState('saving');
      const res = await saveArenaDraft(s.id, {
        language: langToSave,
        sourceCode: codeToSave,
        activeLanguage,
      });
      if (res.ok && res.session) {
        setActiveSession((prev) => (prev ? { ...prev, drafts: res.session.drafts, current_language: res.session.current_language } : res.session));
        setSaveState('saved');
      } else {
        setSaveState('error');
      }
    },
    [saveArenaDraft]
  );

  const handleCodeChange = (newVal) => {
    const code = newVal ?? '';
    setDraftsByLang((prev) => ({ ...prev, [selectedLang]: code }));
    setSaveState('unsaved');
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(() => {
      flushDraft(selectedLang, code, true);
    }, 1500);
  };

  const handleLanguageChange = async (nextLang) => {
    if (nextLang === selectedLang) return;
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    await flushDraft(selectedLang, draftsByLang[selectedLang] || '', false);
    setSelectedLang(nextLang);
    await flushDraft(nextLang, draftsByLang[nextLang] || '', true);
  };

  const handleAgreeAndEnter = async ({ selectedLanguage }) => {
    if (!overview?.challenge?.id || consentSubmitting) return;
    setConsentSubmitting(true);
    setConsentError('');
    resumingFullscreenRef.current = true;
    // Attempt fullscreen on user click gesture immediately
    const enteredFs = await tryRequestFullscreen();
    setIsFullscreen(enteredFs);

    const res = await acceptArenaRules(overview.challenge.id, {
      consentConfirmed: true,
      rulesVersion: overview.rules_version || '2026.1',
      selectedLanguage,
    });
    setConsentSubmitting(false);

    if (!res.ok || !res.session) {
      resumingFullscreenRef.current = false;
      setConsentError(res.error || 'Could not start coding arena session.');
      return;
    }

    const updatedOv = await fetchArenaOverview(overview.challenge.id);
    if (updatedOv.ok && updatedOv.data) {
      hydrateFromOverview(updatedOv.data);
    } else {
      setActiveSession(res.session);
      setShowInstructions(false);
    }

    if (document.fullscreenElement) {
      const fsRes = await enterArenaFullscreen(res.session.id);
      if (fsRes.ok && fsRes.session) {
        setActiveSession(fsRes.session);
        syncTimersFromSession(fsRes.session);
      }
      setRestrictionViolation(null);
      setExitModalOpen(false);
      setExitActionError('');
      resumingFullscreenRef.current = false;
      toast.success('Assessment rules accepted. Fullscreen Coding Arena active.');
    } else {
      resumingFullscreenRef.current = false;
      ensureExitIdempotencyKey();
      setExitActionError('');
      setRestrictionViolation(
        buildRestrictionNotice(
          'FULLSCREEN_REQUIRED',
          'Browser fullscreen is required before coding. Choose Continue Coding to enter fullscreen.'
        )
      );
      setExitModalOpen(true);
      toast.warning('Enable fullscreen mode to unlock the coding arena.');
    }
  };

  const handleResumeCoding = async () => {
    if (resumingSession || exitingSession) return;
    setResumingSession(true);
    setExitActionError('');
    try {
      window.focus?.();
    } catch {
      // ignore focus error
    }
    resumingFullscreenRef.current = true;
    const ok = await tryRequestFullscreen();
    resumingFullscreenRef.current = false;
    const fsActive = Boolean(ok && document.fullscreenElement);
    const visActive = document.visibilityState === 'visible';
    setIsFullscreen(fsActive);
    setIsTabVisible(visActive);
    setIsWindowFocused(typeof document !== 'undefined' ? Boolean(document.hasFocus()) : true);

    if (!fsActive || !visActive) {
      setResumingSession(false);
      setExitModalOpen(true);
      const errMsg = 'Your browser blocked fullscreen mode. Please allow fullscreen to continue coding.';
      setExitActionError(errMsg);
      toast.error(errMsg);
      return;
    }

    if (activeSession?.id) {
      if (exitModalOpenRef.current || restrictionRef.current) {
        await recordArenaEvent(activeSession.id, {
          eventType: 'EXIT_CANCELLED',
          isFullscreen: true,
          isVisible: visActive,
          metadata: {
            trigger: restrictionRef.current?.type || 'MANUAL_EXIT',
          },
        });
      }
      const res = await enterArenaFullscreen(activeSession.id);
      setResumingSession(false);
      if (!res.ok) {
        const errMsg = res.error || 'Unable to resume coding session.';
        setExitActionError(errMsg);
        setExitModalOpen(true);
        toast.error(errMsg);
        return;
      }
      if (res.session) {
        setActiveSession(res.session);
        syncTimersFromSession(res.session);
      }
    } else {
      setResumingSession(false);
    }

    // Cancel any pending navigation / exit action and clear lock state cleanly
    pendingExitActionRef.current = null;
    if (blockerRef.current?.state === 'blocked') {
      try {
        blockerRef.current.reset();
      } catch {
        // ignore blocker reset errors
      }
    }
    exitIdempotencyKeyRef.current = null;
    setIsWindowFocused(typeof document !== 'undefined' ? Boolean(document.hasFocus()) : true);
    setExitModalOpen(false);
    setExitActionError('');
    setRestrictionViolation(null);
    setTimeout(() => {
      try {
        window.focus();
        editorRef.current?.focus?.();
      } catch {
        // ignore focus errors
      }
    }, 50);
  };

  const handleRequestSubmitModal = () => {
    if (!activeSession || submittingCode) return;
    if (overview?.arena_status === 'COMPLETED_ACCEPTED') {
      toast.error('This challenge has already been accepted and locked.');
      return;
    }
    const code = draftsByLang[selectedLang] || '';
    if (!code.trim()) {
      toast.error('Write a non-empty solution before submitting.');
      return;
    }
    if (isArenaLocked || !isFullscreen) {
      toast.error('Restore fullscreen mode and resume coding before submitting.');
      return;
    }
    if (!submitIdempotencyKeyRef.current) {
      submitIdempotencyKeyRef.current =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `arena-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    }
    setSubmitConfirmOpen(true);
  };

  const handleConfirmSubmitCode = async () => {
    if (!activeSession || submittingCode) return;
    const code = draftsByLang[selectedLang] || '';
    if (!code.trim()) {
      toast.error('Write a non-empty solution before submitting.');
      return;
    }
    if (isArenaLocked || !isFullscreen) {
      toast.error('Restore fullscreen mode and resume coding before submitting.');
      return;
    }

    setSubmittingCode(true);
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    await flushDraft(selectedLang, code, true);

    const idemKey =
      submitIdempotencyKeyRef.current ||
      (typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : `arena-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`);

    const res = await submitArenaCode(activeSession.id, {
      language: selectedLang,
      sourceCode: code,
      idempotencyKey: idemKey,
    });
    setSubmittingCode(false);

    if (res.ok) {
      submitIdempotencyKeyRef.current = null;
      pendingExitActionRef.current = null;
      intentionalExitRef.current = true;
      setSubmitConfirmOpen(false);
      setExitModalOpen(false);
      setRestrictionViolation(null);
      setExitActionError('');
      await tryExitFullscreen();
      await refreshData();
      toast.success('Solution submitted for review. Timers paused and no exit attempt used.');
      navigate('/today', { replace: true });
    }
  };

  const handleConfirmExitArena = async () => {
    if (!activeSession || exitingSession || resumingSession) return;
    setExitingSession(true);
    setExitActionError('');
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);

    const exitReason = restrictionRef.current
      ? `restriction_${String(restrictionRef.current.type || 'locked').toLowerCase()}_confirmed_exit`
      : 'student_confirmed_exit';

    const res = await exitArenaSession(activeSession.id, {
      confirmExit: true,
      language: selectedLang,
      sourceCode: draftsByLang[selectedLang] || '',
      reason: exitReason,
      idempotencyKey: ensureExitIdempotencyKey(),
    });
    setExitingSession(false);

    if (!res.ok) {
      // Never exit fullscreen or navigate away if backend could not commit the exit cleanly
      const errMsg =
        res.error || 'Failed to persist session exit on server. No attempt was consumed; please try again.';
      setExitActionError(errMsg);
      return;
    }

    const pendingAction = pendingExitActionRef.current;
    pendingExitActionRef.current = null;
    intentionalExitRef.current = true;
    exitIdempotencyKeyRef.current = null;
    await tryExitFullscreen();
    setExitModalOpen(false);
    setExitActionError('');
    setRestrictionViolation(null);
    toast.warning(
      `Exited Coding Arena (${res.overview?.exits_used ?? 0}/${res.overview?.max_exits ?? MAX_ARENA_EXITS} exits used). Your draft is saved.`
    );

    if (blockerRef.current?.state === 'blocked') {
      blockerRef.current.proceed();
      return;
    }
    if (pendingAction?.type === 'reload') {
      window.location.reload();
      return;
    }
    if (pendingAction?.type === 'internal_path' && pendingAction.path) {
      navigate(pendingAction.path, { replace: true });
      return;
    }
    if (pendingAction?.type === 'external_href' && pendingAction.href) {
      if (pendingAction.target === '_blank') {
        window.open(pendingAction.href, '_blank', 'noopener,noreferrer');
        navigate('/today', { replace: true });
      } else {
        window.location.assign(pendingAction.href);
      }
      return;
    }
    if (pendingAction?.type === 'history_delta' && typeof pendingAction.delta === 'number') {
      if (window.history.length > 1) {
        navigate(pendingAction.delta);
        return;
      }
    }
    navigate('/today', { replace: true });
  };

  const challenge = overview?.challenge;
  const submissions = overview?.submissions || [];
  const isAccepted = overview?.arena_status === 'COMPLETED_ACCEPTED';
  const supportedLangs = overview?.supported_languages || SUPPORTED_LANGUAGES;
  const projectedActiveBonus = useMemo(() => {
    if (!scoringConfig?.codingTimeBonusEnabled) return 0;
    return calculateCodingActiveTimeBonus(totalTimeSeconds, scoringConfig);
  }, [totalTimeSeconds, scoringConfig]);
  const projectedActiveTier = useMemo(() => {
    if (!scoringConfig?.codingTimeBonusEnabled) return null;
    return getMatchingCodingTimeTier(totalTimeSeconds, scoringConfig);
  }, [totalTimeSeconds, scoringConfig]);
  const activeLangMeta = useMemo(() => {
    return (
      supportedLangs.find((l) => l.id === selectedLang) || getLanguageMeta(selectedLang)
    );
  }, [supportedLangs, selectedLang]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F7FC] p-6">
        <div className="card-surface max-w-md rounded-3xl p-8 text-center">
          <Code2 className="mx-auto h-10 w-10 animate-pulse text-[#7357E8]" />
          <h2 className="mt-3 text-lg font-extrabold text-[#252640]">
            Loading Proctored Coding Arena...
          </h2>
          <p className="mt-1 text-xs text-[#777B98]">
            Restoring your saved drafts and session telemetry.
          </p>
        </div>
      </div>
    );
  }

  if (loadError || !overview || !challenge) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F7FC] p-6">
        <div className="card-surface max-w-lg rounded-3xl p-8 text-center">
          <ShieldAlert className="mx-auto h-12 w-12 text-[#C8433E]" />
          <h2 className="mt-4 text-xl font-extrabold text-[#252640]">Coding Arena Unavailable</h2>
          <p className="mt-2 text-sm text-[#525573]">
            {loadError || 'Unable to load this challenge into the Coding Arena.'}
          </p>
          <Link
            to="/today"
            className="mt-6 inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-sm font-bold text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Back to Today&apos;s Quest</span>
          </Link>
        </div>
      </div>
    );
  }

  // Locked / Completed / Attempts Exhausted view
  if (!overview.can_start_or_resume && !activeSession) {
    return (
      <div className="min-h-screen bg-[#F6F7FC] px-4 py-10">
        <div className="mx-auto max-w-3xl space-y-5">
          <div className="card-surface rounded-3xl p-8">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-extrabold text-[#5741C8]">
                Day {challenge.day_number} • {challenge.title}
              </span>
              <ArenaStatusBadge arenaStatus={overview.arena_status} />
            </div>

            <div className="mt-5 flex items-start gap-3 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-5">
              {isAccepted ? (
                <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-[#1E8E68]" />
              ) : (
                <Lock className="mt-0.5 h-6 w-6 shrink-0 text-[#C8433E]" />
              )}
              <div>
                <h2 className="text-lg font-extrabold text-[#252640]">
                  {isAccepted
                    ? 'Challenge Completed & Accepted!'
                    : overview.arena_status === 'ATTEMPTS_EXHAUSTED'
                    ? `Maximum Exit Attempts Reached (${overview.max_exits} / ${overview.max_exits})`
                    : 'Coding Arena Closed'}
                </h2>
                <p className="mt-1 text-sm text-[#525573]">
                  {overview.block_reason ||
                    'You can inspect your submitted solution history below.'}
                </p>
                <p className="mt-2 text-xs font-bold text-[#777B98]">
                  Exits Used: {overview.exits_used} / {overview.max_exits} • Active Solving Time:{' '}
                  {formatDurationClock(overview.accumulated_active_seconds)}
                </p>
              </div>
            </div>

            {submissions.length > 0 && (
              <div className="mt-5 space-y-3">
                <h3 className="text-sm font-extrabold text-[#252640]">
                  Submitted Code History ({submissions.length})
                </h3>
                {submissions.map((sub) => (
                  <div
                    key={sub.id}
                    className="rounded-2xl border border-[#E9E9F2] bg-white p-4 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-extrabold text-[#252640]">
                        Version #{sub.attempt_number} •{' '}
                        {getLanguageMeta(sub.programming_language).label}
                      </span>
                      <span className="font-bold text-[#5741C8]">{sub.verification_status}</span>
                    </div>
                    {sub.source_code && (
                      <pre className="mt-2 max-h-60 overflow-auto rounded-xl bg-[#1E1E2E] p-3 font-mono text-[11px] text-[#E4E7F5]">
                        {sub.source_code}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => navigate('/today')}
                className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-sm font-bold text-white"
              >
                <ArrowLeft className="h-4 w-4" />
                <span>Return to Today&apos;s Quest</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#181926] text-white">
      {/* Top Proctored Arena Toolbar */}
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[#2D3048] bg-[#1E2030] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-lg bg-[#7357E8]/25 px-2.5 py-1 text-xs font-extrabold text-[#C7B8FF]">
            <ShieldCheck className="h-3.5 w-3.5" />
            Day {challenge.day_number}
          </span>
          <h1 className="text-sm font-extrabold text-white sm:text-base">
            {challenge.title}
          </h1>
          <DifficultyBadge difficulty={challenge.difficulty} size="sm" />
          <ArenaStatusBadge arenaStatus={overview.arena_status} size="sm" />
        </div>

        {/* Telemetry + Controls */}
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <div className="flex items-center gap-2 rounded-xl border border-[#343854] bg-[#25283D] px-3 py-1.5">
            <Clock className="h-3.5 w-3.5 text-[#54A9F5]" />
            <span className="font-bold text-[#B8BCD4]">Active:</span>
            <span className="font-mono font-extrabold text-white">
              {formatDurationClock(activeSeconds)}
            </span>
            <span className="text-[#5C6080]">•</span>
            <span className="font-bold text-[#B8BCD4]">Exit/Pause:</span>
            <span className="font-mono font-bold text-[#FFD166]">
              {formatDurationClock(exitModalSeconds)}
            </span>
            <span className="text-[#5C6080]">|</span>
            <span className="font-bold text-[#B8BCD4]">Total:</span>
            <span className="font-mono font-extrabold text-white">
              {formatDurationClock(totalTimeSeconds)}
            </span>
            {scoringConfig?.codingTimeBonusEnabled && (
              <>
                <span className="text-[#5C6080]">•</span>
                <span
                  className="font-bold text-[#FDE68A]"
                  title="Linear bonus: max(0, 30 - floor(total_time_seconds / 60))"
                >
                  Bonus: +{projectedActiveBonus}
                </span>
              </>
            )}
          </div>

          <div
            className={`rounded-xl border px-3 py-1.5 font-extrabold ${
              overview.exits_remaining <= 1
                ? 'border-[#C8433E]/60 bg-[#C8433E]/20 text-[#FF9C98]'
                : 'border-[#343854] bg-[#25283D] text-[#E4E7F5]'
            }`}
          >
            Exits: {overview.exits_used}/{overview.max_exits} ({overview.exits_remaining} left)
          </div>

          {activeSession?.rules_accepted && (
            <button
              type="button"
              onClick={openExitConfirmationModal}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#C8433E]/70 bg-[#C8433E]/20 px-3 py-1.5 text-xs font-extrabold text-[#FF9C98] transition hover:bg-[#C8433E]/35"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Exit Coding Arena</span>
            </button>
          )}
        </div>
      </header>

      {/* Non-dismissible Proctoring Restriction Banner */}
      {isArenaLocked && (
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-[#F59E0B]/40 bg-[#F59E0B]/15 px-4 py-2 text-xs font-bold text-[#FDE68A]">
          <span className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 text-[#FBBF24]" />
            {restrictionViolation?.title || 'Coding Arena Paused'}: Timer paused — confirm Continue Coding or Exit and Consume Attempt.
          </span>
        </div>
      )}

      {/* Split Workspace */}
      <div className="relative flex min-h-0 flex-1 flex-col lg:flex-row">
        {/* Left Problem Statement Pane */}
        <section
          style={{ width: undefined }}
          className="h-1/2 overflow-y-auto border-b border-[#2D3048] bg-[#1B1D2C] p-5 lg:h-full lg:border-r lg:border-b-0"
          data-left-pane="true"
        >
          <div className="hidden lg:block" />
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-xs text-[#9EA3C2]">
                <span className="rounded-lg bg-[#25283D] px-2.5 py-1 font-bold text-[#D4D7EA]">
                  {challenge.topic}
                </span>
                <span className="rounded-lg bg-[#25283D] px-2.5 py-1 font-bold text-[#D4D7EA]">
                  ~{challenge.estimated_time}
                </span>
                <span className="inline-flex items-center gap-1 rounded-lg bg-[#25283D] px-2.5 py-1 font-bold text-[#FDE68A]">
                  <Sparkles className="h-3 w-3" />
                  {user?.name} ({user?.regNo})
                </span>
              </div>
              {scoringConfig?.codingTimeBonusEnabled && (
                <span className="inline-flex items-center gap-1 rounded-lg border border-[#FDE68A]/30 bg-[#F59E0B]/15 px-2.5 py-1 text-[11px] font-bold text-[#FDE68A]">
                  Tier: {projectedActiveTier?.label || 'Active Timer'} (+{projectedActiveBonus} pts)
                </span>
              )}
            </div>

            <div>
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-[#9EA3C2]">
                Problem Statement
              </h2>
              <div className="mt-2">
                <MarkdownContent content={challenge.description} dark />
              </div>
            </div>

            {challenge.input_format && (
              <div className="rounded-2xl border border-[#2D3048] bg-[#222539] p-4">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9EA3C2]">
                  Input Format
                </h3>
                <div className="mt-1.5">
                  <MarkdownContent content={challenge.input_format} dark className="text-xs" />
                </div>
              </div>
            )}

            {challenge.output_format && (
              <div className="rounded-2xl border border-[#2D3048] bg-[#222539] p-4">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9EA3C2]">
                  Output Format
                </h3>
                <div className="mt-1.5">
                  <MarkdownContent content={challenge.output_format} dark className="text-xs" />
                </div>
              </div>
            )}

            {Array.isArray(challenge.examples) && challenge.examples.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9EA3C2]">
                  Examples
                </h3>
                {challenge.examples.map((ex, i) => (
                  <div
                    key={i}
                    className="rounded-2xl border border-[#2D3048] bg-[#222539] p-3.5 text-xs"
                  >
                    <p className="font-extrabold text-[#C7B8FF]">Example {i + 1}</p>
                    {ex.input !== undefined && ex.input !== '' && (
                      <div className="mt-2">
                        <span className="font-bold text-[#9EA3C2]">Input: </span>
                        <code className="rounded bg-[#151724] px-2 py-0.5 font-mono text-[#E4E7F5]">
                          {ex.input}
                        </code>
                      </div>
                    )}
                    {ex.output !== undefined && ex.output !== '' && (
                      <div className="mt-1.5">
                        <span className="font-bold text-[#9EA3C2]">Output: </span>
                        <code className="rounded bg-[#151724] px-2 py-0.5 font-mono text-[#6EE7B7]">
                          {ex.output}
                        </code>
                      </div>
                    )}
                    {ex.explanation && (
                      <p className="mt-1.5 text-[11px] text-[#B8BCD4]">
                        <strong>Explanation:</strong> {ex.explanation}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {challenge.constraints_text && (
              <div className="rounded-2xl border border-[#2D3048] bg-[#222539] p-4">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9EA3C2]">
                  Constraints
                </h3>
                <pre className="mt-2 whitespace-pre-wrap font-mono text-xs text-[#D4D7EA]">
                  {challenge.constraints_text}
                </pre>
              </div>
            )}

            {challenge.hint && (
              <div>
                <button
                  type="button"
                  onClick={() => setShowHint((p) => !p)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#F59E0B]/40 bg-[#F59E0B]/15 px-3 py-2 text-xs font-bold text-[#FDE68A]"
                >
                  <Lightbulb className="h-3.5 w-3.5" />
                  <span>{showHint ? 'Hide Strategy Hint' : 'Reveal Strategy Hint'}</span>
                </button>
                {showHint && (
                  <p className="mt-2 rounded-xl border border-[#F59E0B]/30 bg-[#25283D] p-3 text-xs text-[#FDE68A]">
                    {challenge.hint}
                  </p>
                )}
              </div>
            )}
          </div>
        </section>

        {/* Responsive Divider (Desktop CSS Grid/Flex split helper) */}
        <style>{`
          @media (min-width: 1024px) {
            [data-left-pane="true"] { width: ${leftPanePct}% !important; flex: none; }
            [data-right-pane="true"] { width: ${100 - leftPanePct}% !important; flex: none; }
          }
        `}</style>
        <div
          role="separator"
          aria-orientation="vertical"
          onMouseDown={() => {
            draggingSplitRef.current = true;
          }}
          className="hidden w-1.5 cursor-col-resize bg-[#2D3048] transition hover:bg-[#7357E8] lg:block"
          title="Drag to resize panes"
        />

        {/* Right Code Editor + Submissions + Submit Bar */}
        <section
          data-right-pane="true"
          className="relative flex h-1/2 min-h-0 flex-col bg-[#151722] lg:h-full"
        >
          {/* Editor Header Bar */}
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#2D3048] bg-[#1E2030] px-4 py-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setRightTab('editor')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                  rightTab === 'editor'
                    ? 'bg-[#7357E8] text-white'
                    : 'bg-[#25283D] text-[#B8BCD4] hover:text-white'
                }`}
              >
                <Code2 className="h-3.5 w-3.5" />
                <span>Code Editor</span>
              </button>
              <button
                type="button"
                onClick={() => setRightTab('versions')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                  rightTab === 'versions'
                    ? 'bg-[#7357E8] text-white'
                    : 'bg-[#25283D] text-[#B8BCD4] hover:text-white'
                }`}
              >
                <History className="h-3.5 w-3.5" />
                <span>Submitted ({submissions.length})</span>
              </button>
              <button
                type="button"
                onClick={() => setRightTab('telemetry')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                  rightTab === 'telemetry'
                    ? 'bg-[#7357E8] text-white'
                    : 'bg-[#25283D] text-[#B8BCD4] hover:text-white'
                }`}
              >
                <ShieldAlert className="h-3.5 w-3.5" />
                <span>Proctoring Log</span>
              </button>
            </div>

            <div className="flex items-center gap-2.5">
              <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#9EA3C2]">
                <Save className="h-3 w-3" />
                {saveState === 'saving'
                  ? 'Saving...'
                  : saveState === 'unsaved'
                  ? 'Unsaved'
                  : saveState === 'error'
                  ? 'Save error'
                  : 'Draft Saved'}
              </span>

              <select
                aria-label="Select programming language"
                value={selectedLang}
                onChange={(e) => handleLanguageChange(e.target.value)}
                disabled={!activeSession?.rules_accepted || isArenaLocked}
                className="rounded-lg border border-[#343854] bg-[#25283D] px-2.5 py-1 text-xs font-bold text-white outline-none focus:border-[#7357E8] disabled:opacity-50"
              >
                {supportedLangs.map((lang) => (
                  <option key={lang.id} value={lang.id}>
                    {lang.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Right Pane Content */}
          <div className="relative min-h-0 flex-1 overflow-hidden">
            {rightTab === 'editor' && (
              <div
                ref={editorContainerRef}
                data-testid="arena-editor-guard"
                onCopyCapture={(e) => blockClipboardDomEvent(e, 'Copy')}
                onCutCapture={(e) => blockClipboardDomEvent(e, 'Cut')}
                onPasteCapture={(e) => blockClipboardDomEvent(e, 'Paste')}
                onDropCapture={(e) => blockClipboardDomEvent(e, 'Drag-and-drop')}
                onDragStartCapture={(e) => blockClipboardDomEvent(e, 'Drag')}
                onDragEnterCapture={(e) => blockClipboardDomEvent(e, 'Drag-and-drop')}
                onDragOverCapture={(e) => blockClipboardDomEvent(e, 'Drag-and-drop')}
                onContextMenuCapture={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                }}
                className="relative h-full w-full select-none"
              >
                <div className="flex items-center justify-between border-b border-[#2D3048] bg-[#181A28] px-4 py-1 text-[11px] font-semibold text-[#9EA3C2]">
                  <span>
                    Proctored Editor • Copy, Cut, Paste &amp; Drag-and-Drop Disabled
                  </span>
                  <span className="font-mono text-[#FDE68A]">
                    Active Timer: {formatDurationClock(activeSeconds)}
                  </span>
                </div>
                <div className="h-[calc(100%-26px)] w-full">
                  <Editor
                    height="100%"
                    language={activeLangMeta.monaco_id || activeLangMeta.monacoLanguage || 'python'}
                    theme="vs-dark"
                    value={draftsByLang[selectedLang] ?? ''}
                    onChange={handleCodeChange}
                    onMount={handleEditorMount}
                    options={{
                      fontSize: 14,
                      tabSize: 4,
                      insertSpaces: true,
                      lineNumbers: 'on',
                      minimap: { enabled: false },
                      automaticLayout: true,
                      scrollBeyondLastLine: false,
                      readOnly: isArenaLocked || !isFullscreen || !activeSession?.rules_accepted,
                      wordWrap: 'on',
                      links: false,
                      contextmenu: false,
                      dragAndDrop: false,
                      dropIntoEditor: { enabled: false },
                      emptySelectionClipboard: false,
                      copyWithSyntaxHighlighting: false,
                    }}
                  />
                </div>
              </div>
            )}

            {rightTab === 'versions' && (
              <div className="h-full space-y-3 overflow-y-auto p-4">
                {submissions.length === 0 ? (
                  <div className="rounded-2xl border border-[#2D3048] bg-[#1E2030] p-6 text-center text-xs text-[#9EA3C2]">
                    No code versions submitted yet for this challenge. Submitting saves an immutable snapshot without consuming any exit attempt.
                  </div>
                ) : (
                  submissions.map((sub) => (
                    <div
                      key={sub.id}
                      className="rounded-2xl border border-[#2D3048] bg-[#1E2030] p-4 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-extrabold text-white">
                            Version #{sub.attempt_number} •{' '}
                            {getLanguageMeta(sub.programming_language).label}
                          </span>
                          {sub.is_latest && (
                            <span className="rounded-full bg-[#7357E8]/30 px-2 py-0.5 text-[10px] font-extrabold text-[#C7B8FF]">
                              Latest Review Version
                            </span>
                          )}
                          <span className="text-[#9EA3C2]">
                            {formatISTTimeString(sub.submitted_at)} IST
                          </span>
                        </div>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-extrabold ${
                            sub.verification_status === 'ACCEPTED'
                              ? 'bg-[#1E8E68]/25 text-[#6EE7B7]'
                              : sub.verification_status === 'REJECTED'
                              ? 'bg-[#C8433E]/25 text-[#FF9C98]'
                              : sub.verification_status === 'SUPERSEDED'
                              ? 'bg-[#343854] text-[#D4D7EA]'
                              : 'bg-[#F59E0B]/20 text-[#FDE68A]'
                          }`}
                        >
                          {sub.verification_status === 'PENDING_REVIEW'
                            ? 'PENDING ADMIN VERIFICATION'
                            : sub.verification_status}
                        </span>
                      </div>
                      {sub.rejection_reason && (
                        <p className="mt-2 rounded-lg bg-[#C8433E]/20 px-3 py-1.5 text-[#FF9C98]">
                          Reviewer Note: {sub.rejection_reason}
                        </p>
                      )}
                      {sub.source_code && (
                        <pre className="mt-2 max-h-56 overflow-auto rounded-xl bg-[#12131D] p-3 font-mono text-[11px] text-[#E4E7F5]">
                          {sub.source_code}
                        </pre>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {rightTab === 'telemetry' && (
              <div className="h-full space-y-2.5 overflow-y-auto p-4 text-xs">
                <div className="grid grid-cols-3 gap-2.5">
                  <div className="rounded-xl border border-[#2D3048] bg-[#1E2030] p-3">
                    <p className="text-[#9EA3C2]">Fullscreen Exits</p>
                    <p className="mt-1 text-base font-extrabold text-white">
                      {activeSession?.fullscreen_exit_count ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#2D3048] bg-[#1E2030] p-3">
                    <p className="text-[#9EA3C2]">Tab Switches</p>
                    <p className="mt-1 text-base font-extrabold text-white">
                      {activeSession?.visibility_hidden_count ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#2D3048] bg-[#1E2030] p-3">
                    <p className="text-[#9EA3C2]">Window Blurs</p>
                    <p className="mt-1 text-base font-extrabold text-white">
                      {activeSession?.blur_count ?? 0}
                    </p>
                  </div>
                </div>
                {(activeSession?.events || []).map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between rounded-xl border border-[#2D3048] bg-[#1E2030] px-3 py-2"
                  >
                    <span className="font-bold text-[#E4E7F5]">
                      {formatProctoringEventLabel(ev.event_type)}
                    </span>
                    <span className="font-mono text-[11px] text-[#9EA3C2]">
                      {formatISTTimeString(ev.event_timestamp)} IST (active{' '}
                      {formatDurationClock(ev.active_seconds_snapshot)})
                    </span>
                  </div>
                ))}
              </div>
            )}

          </div>

          {/* Bottom Action Bar */}
          <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-[#2D3048] bg-[#1E2030] px-4 py-3">
            <div className="text-[11px] text-[#9EA3C2]">
              Submissions go directly to administrator evaluation on Decade Dash. Submitting does{' '}
              <strong className="text-white">not</strong> consume an exit attempt.
            </div>
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => flushDraft(selectedLang, draftsByLang[selectedLang] || '', true)}
                disabled={!activeSession?.rules_accepted || isArenaLocked}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#343854] bg-[#25283D] px-3.5 py-2 text-xs font-bold text-[#E4E7F5] transition hover:bg-[#2E324B] disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" />
                <span>Save Draft</span>
              </button>

              <button
                type="button"
                onClick={handleRequestSubmitModal}
                disabled={submittingCode || !activeSession?.rules_accepted || !isFullscreen || isArenaLocked}
                className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2 text-xs font-extrabold text-white shadow-sm transition disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                <span>{submittingCode ? 'Submitting Code...' : 'Submit for Verification'}</span>
              </button>
            </div>
          </footer>
        </section>
      </div>

      {/* Mandatory Rules & Instructions Modal */}
      <InstructionsModal
        isOpen={showInstructions}
        challengeTitle={challenge.title}
        dayNumber={challenge.day_number}
        exitsUsed={overview.exits_used}
        exitsRemaining={overview.exits_remaining}
        maxExits={overview.max_exits}
        hasActiveSession={Boolean(activeSession)}
        supportedLanguages={supportedLangs}
        initialLanguage={selectedLang}
        rulesList={overview.assessment_rules || CODING_ASSESSMENT_RULES}
        consentStatement={overview.consent_statement || ARENA_CONSENT_STATEMENT}
        isSubmitting={consentSubmitting}
        errorMessage={consentError}
        onClose={() => navigate('/today')}
        onEnterArena={handleAgreeAndEnter}
      />

      {/* Unified Mandatory Strict Exit / Interruption Confirmation Modal */}
      {(exitModalOpen || isArenaLocked) && (
        <div
          data-testid="arena-exit-confirmation-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="arena-exit-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F101A]/90 p-4 backdrop-blur-md"
        >
          <div className="w-full max-w-lg rounded-3xl border border-[#F59E0B]/40 bg-[#1E2030] p-6 text-white shadow-2xl">
            <div className="flex items-start gap-3.5">
              <div className="mt-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#F59E0B]/15 text-[#FBBF24]">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 rounded-full border border-[#F59E0B]/40 bg-[#F59E0B]/10 px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wide text-[#FDE68A]">
                    <PauseCircle className="h-3 w-3" />
                    <span>Timer Paused • Confirmation Required</span>
                  </span>
                </div>
                <h3 id="arena-exit-modal-title" className="mt-2.5 text-lg font-extrabold text-white">
                  Exit Coding Arena?
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#E4E7F5]">
                  Leaving the coding arena will consume one of your remaining attempts. Are you sure you want to continue?
                </p>

                {restrictionViolation?.message && (
                  <p className="mt-2.5 rounded-xl border border-[#2D3048] bg-[#151722] px-3 py-2 text-[11px] leading-relaxed text-[#B8BCD4]">
                    <span className="font-bold text-[#FDE68A]">
                      {restrictionViolation.title}:
                    </span>{' '}
                    {restrictionViolation.message}
                  </p>
                )}

                <div className="mt-3 grid grid-cols-2 gap-2.5 rounded-2xl border border-[#2D3048] bg-[#151722] p-3 text-[11px]">
                  <div>
                    <p className="font-bold text-[#9EA3C2]">Active Timer Status</p>
                    <p className="mt-0.5 font-extrabold text-[#FDE68A]">
                      Paused at {formatDurationClock(activeSeconds)}
                    </p>
                  </div>
                  <div>
                    <p className="font-bold text-[#9EA3C2]">Current Attempts Used</p>
                    <p className="mt-0.5 font-extrabold text-[#E4E7F5]">
                      {overview.exits_used} / {overview.max_exits} ({overview.exits_remaining} left)
                    </p>
                  </div>
                </div>

                <p className="mt-2.5 rounded-xl bg-[#C8433E]/20 px-3 py-2 text-xs font-bold text-[#FF9C98]">
                  0 attempts deducted if you Continue Coding. If you exit: {overview.exits_used + 1} /{' '}
                  {overview.max_exits} exits used ({Math.max(0, overview.exits_remaining - 1)} remaining). Your
                  code draft remains saved.
                </p>

                {exitActionError && (
                  <p
                    role="alert"
                    className="mt-2.5 rounded-xl border border-[#C8433E]/60 bg-[#C8433E]/25 px-3 py-2 text-xs font-bold text-[#FFD2D0]"
                  >
                    {exitActionError}
                  </p>
                )}
              </div>
            </div>

            <div className="mt-5 flex flex-wrap justify-end gap-2.5">
              <button
                type="button"
                disabled={exitingSession || resumingSession}
                onClick={handleResumeCoding}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#343854] bg-[#25283D] px-4 py-2 text-xs font-extrabold text-white transition hover:bg-[#2F334D] disabled:opacity-50"
              >
                <Maximize2 className="h-3.5 w-3.5" />
                <span>{resumingSession ? 'Restoring Fullscreen...' : 'Continue Coding'}</span>
              </button>
              <button
                type="button"
                disabled={exitingSession || resumingSession}
                onClick={handleConfirmExitArena}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#C8433E] px-4 py-2 text-xs font-extrabold text-white transition hover:bg-[#B23732] disabled:opacity-50"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>{exitingSession ? 'Exiting...' : 'Exit and Consume Attempt'}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mandatory Submit Solution Confirmation Modal */}
      {submitConfirmOpen && (
        <div
          data-testid="arena-submit-confirmation-modal"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
        >
          <div className="w-full max-w-lg rounded-3xl border border-[#343854] bg-[#1E2030] p-6 text-white shadow-2xl">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#7357E8]/25 text-[#C7B8FF]">
                <Send className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-lg font-extrabold text-white">
                  Confirm Code Submission
                </h3>
                <div className="mt-2.5 space-y-2 text-xs leading-relaxed text-[#D4D7EA]">
                  <p>
                    Only this submitted version will be considered for admin review. Once confirmed, you will exit the Coding Arena without using an exit attempt, and all timers will pause until your code is reviewed or you re-enter.
                  </p>
                  <p className="font-bold text-[#6EE7B7]">
                    Once your solution is accepted, this challenge will be completed and locked.
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#2D3048] bg-[#151722] px-4 py-3 text-xs">
              <span>
                Language: <strong className="text-[#C7B8FF]">{activeLangMeta.label}</strong>
              </span>
              <span>
                Lines:{' '}
                <strong className="font-mono text-white">
                  {(draftsByLang[selectedLang] || '').split('\n').length}
                </strong>
              </span>
              <span className="font-bold text-[#6EE7B7]">0 exit attempts consumed</span>
            </div>

            <div className="mt-5 flex flex-wrap justify-end gap-2.5">
              <button
                type="button"
                disabled={submittingCode}
                onClick={() => {
                  submitIdempotencyKeyRef.current = null;
                  setSubmitConfirmOpen(false);
                }}
                className="rounded-xl border border-[#343854] bg-[#25283D] px-4 py-2 text-xs font-bold text-white hover:bg-[#2F334D] disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submittingCode}
                onClick={handleConfirmSubmitCode}
                className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-5 py-2 text-xs font-extrabold text-white shadow-sm disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                <span>
                  {submittingCode ? 'Submitting...' : 'Confirm & Submit'}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
