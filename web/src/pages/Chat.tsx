import { Linkified } from '../components/Linkified';
import { ChatText } from '../components/ChatText';
import { useEffect, useLayoutEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router';
import {
  ArrowUp,
  CalendarDays,
  CheckCheck,
  ClipboardPaste,
  FileText,
  Lightbulb,
  MessageCircle,
  Paperclip,
  Plus,
} from 'lucide-react';
import { useApp } from '../AppContext';
import { ChatLibrary } from '../chat/ChatLibrary';
import { type ChatMessage, type ChatReply, type SuggestedEvent } from '../api/types';
import { Feedback } from '../components/Feedback';
import { AiActivity } from '../components/AiActivity';
import { ErrorNotice, FallbackNotice, Modal, SourceChip } from '../components/ui';
import { useAction } from '../hooks';
import { LimitedTextarea } from '../components/LimitedTextarea';

function whoMightKnow(reply: Extract<ChatReply, { kind: 'unknown' }>) {
  const parts = [
    reply.ask?.who && `Who might know: ${reply.ask.who}`,
    reply.look_in && `Look in: ${reply.look_in}`,
  ].filter(Boolean);
  return parts.join(' · ');
}

/** Which suggested events the member chose to keep a conversation in General for (per device, best effort). */
function keptKey(threadId: string) {
  return `clubops.chat.kept-general.${threadId}`;
}
function readKept(threadId?: string): string[] {
  if (!threadId) return [];
  try {
    const value: unknown = JSON.parse(window.localStorage.getItem(keptKey(threadId)) ?? '[]');
    return Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : [];
  } catch {
    return [];
  }
}

/** Under a General reply about one event: file the conversation under that event, or keep it here (C-69). */
function MoveSuggestion({
  event,
  disabled,
  onMove,
  onKeep,
}: {
  event: SuggestedEvent;
  disabled: boolean;
  onMove: () => void;
  onKeep: () => void;
}) {
  return (
    <div className="chat-move" role="group" aria-label="Where this conversation belongs">
      <span className="chat-move-note">
        This conversation is about <strong>{event.title}</strong>.
      </span>
      <div className="chat-move-actions">
        <button type="button" className="button small primary" disabled={disabled} onClick={onMove}>
          <CalendarDays size={14} /> Move it to this event
        </button>
        <button type="button" className="button small" disabled={disabled} onClick={onKeep}>
          Keep in General
        </button>
      </div>
    </div>
  );
}

function Reply({
  reply,
  id,
  suggestion,
}: {
  reply: ChatReply;
  id: string;
  suggestion?: ReactNode;
}) {
  return (
    <div className="reply-content">
      {reply.kind === 'chat' ? (
        <ChatText text={reply.text} />
      ) : reply.kind === 'unknown' ? (
        <>
          <ChatText text={reply.text} />
          {whoMightKnow(reply) && <p className="reply-caption">{whoMightKnow(reply)}</p>}
        </>
      ) : reply.kind === 'learned' ? (
        <div className="learned-card">
          <CheckCheck size={18} />
          <div>
            <strong>{reply.review_id ? 'New fact sent for review' : 'No new fact proposed'}</strong>
            <p>
              <Linkified text={reply.text} compact />
            </p>
            {reply.review_id && (
              <Link to={`/review?item=${encodeURIComponent(reply.review_id)}`}>
                Review it before the club relies on it →
              </Link>
            )}
          </div>
        </div>
      ) : (
        <>
          <ChatText text={reply.text} />
          {reply.basis === 'disputed' && (
            <div className="notice warning">
              <span>
                These sources disagree.{' '}
                <Link
                  to={
                    reply.review_id
                      ? `/review?item=${encodeURIComponent(reply.review_id)}`
                      : '/review'
                  }
                >
                  Review the disagreement
                </Link>{' '}
                before relying on this answer.
              </span>
            </div>
          )}
          <div className="source-list">
            {reply.event_source && (
              <Link
                className="source-chip"
                to={`/events/${encodeURIComponent(reply.event_source)}`}
              >
                <FileText size={11} /> Event details
              </Link>
            )}
            {reply.citations.map((source) => (
              <SourceChip key={source.item_id} source={source} />
            ))}
          </div>
        </>
      )}
      {'fallback' in reply && reply.fallback && <FallbackNotice />}
      {suggestion}
      <Feedback id={id} />
    </div>
  );
}

export default function Chat() {
  const { me } = useApp();
  return <ChatLibrary key={JSON.stringify([me.club.id, me.user.member_id])} panel={ChatPanel} />;
}

export interface ChatPanelProps {
  initialMessages?: ChatMessage[];
  /** The saved conversation this panel continues; absent until the first reply creates one. */
  threadId?: string;
  eventId?: string;
  onThread?: (threadId: string) => void;
  onActivity?: (pending: boolean) => void;
  eventTitle?: string;
  suggestions?: string[];
  /** General only: file this conversation under the event a reply was about (C-69). */
  onMoveToEvent?: (threadId: string, event: SuggestedEvent) => Promise<boolean>;
}

/** The + beside the message box: add a document file or paste text. Closes on Escape or a click outside. */
function AddMenu({
  canUpload,
  formats,
  disabled,
  onUpload,
  onPaste,
}: {
  canUpload: boolean;
  formats: string;
  disabled: boolean;
  onUpload: () => void;
  onPaste: () => void;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const menuId = useId();
  useEffect(() => {
    if (!open) return;
    menu.current?.querySelector<HTMLButtonElement>('button')?.focus();
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent) {
        if (event.key !== 'Escape') return;
        setOpen(false);
        trigger.current?.focus();
      } else if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    window.addEventListener('pointerdown', close);
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('pointerdown', close);
      window.removeEventListener('keydown', close);
    };
  }, [open]);
  function choose(action: () => void) {
    trigger.current?.focus();
    setOpen(false);
    action();
  }
  return (
    <div className="composer-add" ref={root}>
      <button
        ref={trigger}
        type="button"
        className="composer-icon"
        aria-label="Add a document"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        disabled={disabled}
        onClick={() => setOpen(!open)}
      >
        <Plus size={19} />
      </button>
      {open && (
        <div
          className="composer-menu"
          role="menu"
          id={menuId}
          ref={menu}
          onKeyDown={(event) => {
            if (event.key === 'Tab') {
              trigger.current?.focus();
              setOpen(false);
              return;
            }
            if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
            event.preventDefault();
            const items = [...event.currentTarget.querySelectorAll('button')];
            const current = items.indexOf(event.target as HTMLButtonElement);
            const next =
              event.key === 'Home'
                ? 0
                : event.key === 'End'
                  ? items.length - 1
                  : (current + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
            items[next]?.focus();
          }}
        >
          {canUpload && (
            <button type="button" role="menuitem" tabIndex={-1} onClick={() => choose(onUpload)}>
              <Paperclip size={16} />
              <span>
                Upload a document
                <small>{formats}</small>
              </span>
            </button>
          )}
          <button type="button" role="menuitem" tabIndex={-1} onClick={() => choose(onPaste)}>
            <ClipboardPaste size={16} />
            <span>
              Paste text
              <small>An email, message or notes</small>
            </span>
          </button>
        </div>
      )}
    </div>
  );
}

function ChatPanel({
  initialMessages = [],
  threadId: initialThreadId,
  eventId,
  onThread,
  onActivity,
  eventTitle,
  onMoveToEvent,
  suggestions = [
    'What do I need for an event with outside guests?',
    'Who do we contact about the venue?',
    'What did we learn from the last run?',
  ],
}: ChatPanelProps) {
  const { api, me, hasFeature, refresh, notify } = useApp();
  const canEdit = hasFeature('chat');
  const canUpload = hasFeature('upload');
  const formats =
    api.mode === 'http' ? 'TXT, MD, CSV, EML or XLSX · up to 2 MB' : 'PDF or text · up to 10 MB';

  const [search] = useSearchParams();
  const [messages, setMessages] = useState(initialMessages);
  const [threadId, setThreadId] = useState(initialThreadId);
  const [kept, setKept] = useState(() => readKept(initialThreadId));
  const [moving, setMoving] = useState(false);
  const lastReplyId = [...messages].reverse().find((m) => m.role === 'assistant')?.id;
  function keepInGeneral(eventId: string) {
    if (!threadId) return;
    const next = [...kept, eventId];
    setKept(next);
    try {
      window.localStorage.setItem(keptKey(threadId), JSON.stringify(next));
    } catch {
      // Storage may be unavailable (private window); the choice then lasts until the page is left.
    }
  }
  function suggestionFor(message: ChatMessage) {
    const event = message.reply?.suggested_event;
    if (!event || !onMoveToEvent || !threadId || !canEdit) return undefined;
    if (message.id !== lastReplyId || kept.includes(event.event_id)) return undefined;
    return (
      <MoveSuggestion
        event={event}
        disabled={moving || action.pending}
        onMove={async () => {
          setMoving(true);
          const moved = await onMoveToEvent(threadId, event);
          if (!moved) setMoving(false);
        }}
        onKeep={() => keepInGeneral(event.event_id)}
      />
    );
  }
  const [text, setText] = useState(
    search.get('prepare') === '1'
      ? 'For the next cabinet: what happened, what worked, and what still needs checking: '
      : search.get('role')
        ? `What should the ${search.get('role')?.replaceAll('_', ' ')} know?`
        : '',
  );
  const [mode, setMode] = useState<'ask' | 'teach'>(
    search.get('prepare') === '1' ? 'teach' : 'ask',
  );
  const [paste, setPaste] = useState(false);
  const [document, setDocument] = useState('');
  // What "Try again" repeats: a failed upload needs the file picked again, not a text send.
  const [lastAction, setLastAction] = useState<'send' | 'upload'>('send');
  const action = useAction();
  const sending = useRef(false);
  const messageViewport = useRef<HTMLDivElement>(null);
  const followLatest = useRef(true);
  const manualScroll = useRef(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const viewport = messageViewport.current;
    if (!viewport || !followLatest.current) return;
    manualScroll.current = false;
    viewport.scrollTo({
      top: viewport.scrollHeight,
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
        ? 'instant'
        : 'smooth',
    });
  }, [messages, api.mode, action.pending]);
  // The message box grows with what is typed, up to a limit, like other chat apps.
  useLayoutEffect(() => {
    const box = input.current;
    if (!box) return;
    box.style.height = 'auto';
    box.style.height = `${Math.min(box.scrollHeight, 220)}px`;
  }, [text]);

  function begin() {
    if (sending.current) return false;
    sending.current = true;
    onActivity?.(true);
    return true;
  }
  function finish() {
    sending.current = false;
    onActivity?.(false);
  }

  async function send(content = text, inputMode = mode) {
    if (!content.trim() || !canEdit || !begin()) return;
    setLastAction('send');
    followLatest.current = true;
    const submitted = content;
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: 'user', text: submitted };
    setMessages([...messages, userMessage]);
    setText('');
    const result = await action.run(() => {
      if (inputMode === 'teach') return api.teach(content, { threadId, eventId });
      return api.ask(submitted, { threadId, eventId });
    });
    if (result.ok) {
      const completed: ChatMessage[] = [
        ...messages,
        userMessage,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          text: result.value.text,
          reply: result.value,
        },
      ];
      setMessages(completed);
      if (result.value.thread_id) {
        setThreadId(result.value.thread_id);
        onThread?.(result.value.thread_id);
      }
      setPaste(false);
      setDocument('');
      refresh();
    } else {
      setMessages(messages);
      if (inputMode === 'ask' || !paste) setText(content);
    }
    finish();
  }

  async function upload(file: File) {
    if (!canUpload || !begin()) return;
    setLastAction('upload');
    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      text: `Uploaded ${file.name}`,
      attachment: { title: file.name },
    };
    setMessages([...messages, userMessage]);
    const result = await action.run(() => api.upload(file));
    if (result.ok) {
      const completed: ChatMessage[] = [
        ...messages,
        userMessage,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          text: 'Added to your club’s documents. Nothing in it is used until a cabinet member approves it in Review.',
          attachment: { title: result.value.title, item_id: result.value.item_id },
        },
      ];
      setMessages(completed);
      notify('Document uploaded for review. Its contents are not approved yet.');
      refresh();
    } else {
      setMessages(messages);
    }
    finish();
  }

  const empty = messages.length === 0;
  const firstName = me.user.name.split(' ')[0];

  const composer = canEdit ? (
    <div className="chat-compose">
      <form
        className="composer"
        data-mode={mode}
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <label className="sr-only" htmlFor="chat-input">
          {mode === 'ask' ? 'Ask your club' : 'Teach your club'}
        </label>
        <LimitedTextarea
          id="chat-input"
          ref={input}
          rows={1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={2000}
          placeholder={
            mode === 'ask'
              ? eventTitle
                ? `Ask about ${eventTitle}…`
                : 'Ask about an event, a contact or a lesson…'
              : 'What should the club remember? It goes to Review first.'
          }
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <div className="composer-bar">
          <AddMenu
            canUpload={canUpload}
            formats={formats}
            disabled={action.pending}
            onUpload={() => fileInput.current?.click()}
            onPaste={() => setPaste(true)}
          />
          <div className="composer-modes" role="group" aria-label="Message type">
            <button type="button" aria-pressed={mode === 'ask'} onClick={() => setMode('ask')}>
              <MessageCircle size={14} /> Ask
            </button>
            <button type="button" aria-pressed={mode === 'teach'} onClick={() => setMode('teach')}>
              <Lightbulb size={14} /> Teach the club
            </button>
          </div>
          <button
            className="send-button"
            aria-label={mode === 'ask' ? 'Ask ClubOps' : 'Send fact for review'}
            disabled={action.pending || !text.trim()}
          >
            <ArrowUp size={18} strokeWidth={2.4} />
          </button>
        </div>
      </form>
      {canUpload && (
        <input
          className="sr-only"
          type="file"
          tabIndex={-1}
          accept={api.mode === 'http' ? '.pdf,.txt,.md,.csv,.eml,.xlsx' : '.pdf,.txt'}
          ref={fileInput}
          aria-label="Upload source document"
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = '';
            if (file) upload(file);
          }}
        />
      )}
      {mode === 'teach' && (
        <p className="compose-note">A cabinet member must approve what you teach.</p>
      )}
      <ErrorNotice
        message={action.error}
        retry={
          paste
            ? undefined
            : lastAction === 'upload'
              ? () => fileInput.current?.click()
              : () => send()
        }
        retryLabel={lastAction === 'upload' ? 'Choose the file again' : undefined}
      />
    </div>
  ) : (
    <div className="chat-compose">
      <p className="inline-note">
        Your role cannot send chat messages. Browse Knowledge for your club's approved facts.
      </p>
    </div>
  );

  return (
    <>
      <section
        className={`chat-workspace${empty ? ' is-empty' : ''}`}
        aria-label={eventTitle ? `Chat about ${eventTitle}` : 'Chat'}
      >
        <div
          className="chat-messages"
          ref={messageViewport}
          onWheel={() => {
            manualScroll.current = true;
          }}
          onTouchStart={() => {
            manualScroll.current = true;
          }}
          onPointerDown={() => {
            manualScroll.current = true;
          }}
          onKeyDown={() => {
            manualScroll.current = true;
          }}
          onScroll={(event) => {
            if (!manualScroll.current) return;
            const view = event.currentTarget;
            followLatest.current = view.scrollHeight - view.scrollTop - view.clientHeight < 96;
          }}
          aria-live="polite"
          aria-relevant="additions"
        >
          {empty ? (
            <div className="chat-welcome">
              <h2>{eventTitle ? `Ask about ${eventTitle}` : `How can I help, ${firstName}?`}</h2>
              <p>
                {eventTitle
                  ? 'Answers use this event’s details and your club’s approved knowledge.'
                  : 'Ask about events, contacts and lessons, or teach the club something new.'}
              </p>
            </div>
          ) : (
            <div className="chat-thread">
              {messages.map((message) => (
                <article className={`chat-message message-${message.role}`} key={message.id}>
                  {message.role === 'assistant' && (
                    <span className="assistant-avatar" aria-hidden="true">
                      c.
                    </span>
                  )}
                  <div className="message-body">
                    <div className="message-author sr-only">
                      {message.role === 'assistant' ? 'ClubOps' : me.user.name}
                    </div>
                    {message.reply ? (
                      <Reply
                        reply={message.reply}
                        id={message.id}
                        suggestion={suggestionFor(message)}
                      />
                    ) : message.attachment && message.role === 'user' ? (
                      <div className="attachment-card">
                        <FileText size={18} />
                        <span>
                          {message.attachment.title}
                          <small>Document</small>
                        </span>
                      </div>
                    ) : message.attachment?.item_id ? (
                      <div className="reply-content">
                        <p>
                          <Linkified text={message.text} compact />
                        </p>
                        <div className="source-list">
                          <Link
                            className="source-chip"
                            to={`/knowledge/${encodeURIComponent(message.attachment.item_id)}`}
                          >
                            {message.attachment.title}
                          </Link>
                          <Link className="source-chip" to="/review">
                            Open Review
                          </Link>
                        </div>
                      </div>
                    ) : (
                      <p>
                        <Linkified text={message.text} compact />
                      </p>
                    )}
                  </div>
                </article>
              ))}
              {action.pending && (
                <div className="chat-message message-assistant thinking" role="status">
                  <span className="assistant-avatar" aria-hidden="true">
                    c.
                  </span>
                  <span className="thinking-dots" aria-label="Thinking">
                    <i />
                    <i />
                    <i />
                  </span>
                </div>
              )}
            </div>
          )}
        </div>
        {composer}
        {empty && canEdit && mode === 'ask' && (
          <div className="suggestions">
            {suggestions.map((question) => (
              <button
                key={question}
                type="button"
                onClick={() => {
                  setText(question);
                  input.current?.focus();
                }}
              >
                {question}
              </button>
            ))}
          </div>
        )}
      </section>
      <Modal open={paste} title="Paste text" onClose={() => setPaste(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(document, 'teach');
          }}
        >
          <p>
            Paste an authorized email, message or document. Proposed lessons go to Review first.
          </p>
          <label className="field">
            <span>Document text</span>
            <LimitedTextarea
              rows={10}
              maxLength={20000}
              required
              value={document}
              onChange={(e) => setDocument(e.target.value)}
              placeholder="Paste the text here…"
            />
          </label>
          <div className="form-actions">
            <button className="button primary" disabled={action.pending || !document.trim()}>
              {action.pending ? 'Preparing proposals…' : 'Send for review'}
            </button>
            <button type="button" className="button" onClick={() => setPaste(false)}>
              Cancel
            </button>
          </div>
          <ErrorNotice message={action.error} />
          {action.pending && <AiActivity label="Preparing proposed lessons…" />}
        </form>
      </Modal>
    </>
  );
}
