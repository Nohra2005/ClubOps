import { useEffect, useId, useRef, useState, type ComponentType, type ReactNode } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import {
  ArrowUpRight,
  CalendarDays,
  ChevronDown,
  MessageCircle,
  SquarePen,
  Trash2,
} from 'lucide-react';
import { useApp } from '../AppContext';
import type { ChatMessage, ChatThreadSummary, EventSummary } from '../api/types';
import { ErrorNotice, Modal, PageHeading, Resource } from '../components/ui';
import { useAction, useResource } from '../hooks';
import type { ChatPanelProps } from '../pages/Chat';

export function ChatLibrary({ panel: Panel }: { panel: ComponentType<ChatPanelProps> }) {
  const { api } = useApp();
  const [search] = useSearchParams();
  const eventId = search.get('event');
  const events = useResource(() => api.events(), [api], true);
  const threads = useResource(() => api.chatThreads(eventId), [api, eventId], true);
  const event = events.value?.find((item) => item.event_id === eventId);

  const spaces = (
    <nav aria-label="Chat spaces">
      <Link className="chat-scope" to="/chat" aria-current={!eventId ? 'page' : undefined}>
        <MessageCircle size={16} /> General
      </Link>
      <h2>Events</h2>
      <Resource
        loading={events.loading && !events.value}
        error={events.error}
        retry={events.reload}
      >
        {events.value?.length === 0 && <p>No events yet</p>}
        {events.value?.map((item) => (
          <Link
            className="chat-scope"
            key={item.event_id}
            to={`/chat?event=${encodeURIComponent(item.event_id)}`}
            aria-current={eventId === item.event_id ? 'page' : undefined}
          >
            <CalendarDays size={16} /> <span>{item.title}</span>
          </Link>
        ))}
      </Resource>
      <Link className="button chat-event-link" to="/events">
        Manage events
      </Link>
    </nav>
  );

  return (
    <>
      <PageHeading title="Chat" />
      {eventId && !event ? (
        <div className="chat-library">
          <aside className="chat-library-nav">{spaces}</aside>
          <Resource loading={events.loading} error={events.error} retry={events.reload}>
            <div>
              <p>This event is unavailable.</p>
              <Link className="button" to="/chat">
                Go to General
              </Link>
            </div>
          </Resource>
        </div>
      ) : (
        <ChatScope
          key={JSON.stringify([
            eventId,
            search.get('prepare'),
            search.get('role'),
            search.get('new'),
          ])}
          event={event}
          threads={threads.value ?? []}
          threadsLoading={threads.loading && !threads.value}
          threadsError={threads.error}
          reloadThreads={threads.reload}
          panel={Panel}
          spaces={spaces}
        />
      )}
    </>
  );
}

function ChatScope({
  event,
  threads,
  threadsLoading,
  threadsError,
  reloadThreads,
  panel: Panel,
  spaces,
}: {
  event?: EventSummary;
  threads: ChatThreadSummary[];
  threadsLoading: boolean;
  threadsError?: string;
  reloadThreads: () => void;
  spaces: ReactNode;
  panel: ComponentType<ChatPanelProps>;
}) {
  const { api, hasFeature, notify } = useApp();
  const canEdit = hasFeature('chat');
  const navigate = useNavigate();
  const [search] = useSearchParams();
  const move = useAction();
  // The open conversation: `activeId` is null until the first reply creates it on the server.
  // `panelKey` only changes when a different conversation is opened, so a new chat keeps its
  // messages when it gains an id.
  const [activeId, setActiveId] = useState<string | null>(null);
  const [panelKey, setPanelKey] = useState('new-0');
  const [initial, setInitial] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [removing, setRemoving] = useState<ChatThreadSummary | null>(null);
  const open = useAction();
  const remove = useAction();
  const historyId = useId();
  const historyToggle = useRef<HTMLButtonElement>(null);
  const conversationHeading = useRef<HTMLHeadingElement>(null);

  // A conversation just moved here from General (or linked directly) opens straight away (C-69).
  const linked = useRef(search.get('thread'));
  useEffect(() => {
    const id = linked.current;
    linked.current = null;
    if (id) void openThread(id);
  }, []);

  async function moveToEvent(threadId: string, target: { event_id: string; title: string }) {
    const result = await move.run(() => api.moveChatThread(threadId, target.event_id));
    if (!result.ok) return false;
    notify(`Conversation moved to ${target.title}.`);
    navigate(
      `/chat?event=${encodeURIComponent(target.event_id)}&thread=${encodeURIComponent(threadId)}`,
    );
    return true;
  }

  function startNew() {
    setActiveId(null);
    setInitial([]);
    setPanelKey(`new-${crypto.randomUUID()}`);
    open.clearError();
  }
  async function openThread(id: string) {
    const result = await open.run(() => api.chatThread(id));
    if (!result.ok) return;
    setActiveId(id);
    setInitial(result.value.messages);
    setPanelKey(`thread-${id}-${crypto.randomUUID()}`);
    if (expanded && historyToggle.current?.getClientRects().length) {
      conversationHeading.current?.focus({ preventScroll: true });
    }
    setExpanded(false);
  }
  async function confirmRemove() {
    if (!removing) return;
    const result = await remove.run(() => api.deleteChatThread(removing.id));
    if (!result.ok) return;
    if (removing.id === activeId) startNew();
    setRemoving(null);
    reloadThreads();
  }

  return (
    <div className="chat-library">
      <aside className="chat-library-nav" data-expanded={expanded}>
        <button
          ref={historyToggle}
          type="button"
          className="chat-library-toggle"
          aria-expanded={expanded}
          aria-controls={historyId}
          onClick={() => setExpanded(!expanded)}
        >
          <MessageCircle size={16} /> Chat history <ChevronDown size={16} />
        </button>
        <div id={historyId} className="chat-library-nav-content">
          {spaces}
          <nav className="chat-threads" aria-label="Conversations">
            <h2>Conversations</h2>
            {threadsLoading && <p>Loading conversations…</p>}
            {threadsError && !threadsLoading && (
              <div className="chat-history-error">
                <p>Conversations could not load.</p>
                <button type="button" className="button small" onClick={reloadThreads}>
                  Try again
                </button>
              </div>
            )}
            {!threadsLoading && !threadsError && threads.length === 0 && (
              <p>No conversations yet</p>
            )}
            {threads.map((thread) => (
              <div className="chat-thread-row" key={thread.id}>
                <button
                  className="chat-scope"
                  aria-current={activeId === thread.id ? 'true' : undefined}
                  disabled={pending || open.pending}
                  onClick={() => openThread(thread.id)}
                >
                  <MessageCircle size={14} />
                  <span>{thread.title}</span>
                </button>
                {canEdit && (
                  <button
                    type="button"
                    className="chat-thread-delete"
                    aria-label={`Delete conversation ${thread.title}`}
                    disabled={pending}
                    onClick={() => {
                      remove.clearError();
                      setRemoving(thread);
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            ))}
          </nav>
        </div>
      </aside>
      <div className="chat-library-main">
        <header className="chat-scope-heading">
          <h2 ref={conversationHeading} tabIndex={-1}>
            {event?.title ?? 'General'}
          </h2>
          <div className="chat-scope-actions">
            {event && (
              <Link className="button" to={`/events/${encodeURIComponent(event.event_id)}`}>
                View event <ArrowUpRight size={14} aria-hidden="true" />
              </Link>
            )}
            {canEdit && (
              <button
                className="button primary"
                disabled={pending || open.pending}
                onClick={startNew}
              >
                <SquarePen size={16} /> New chat
              </button>
            )}
          </div>
        </header>
        <ErrorNotice message={open.error} />
        <ErrorNotice message={move.error} />
        <Panel
          key={panelKey}
          initialMessages={initial}
          threadId={activeId ?? undefined}
          eventId={event?.event_id}
          eventTitle={event?.title}
          onThread={(id) => {
            setActiveId(id);
            reloadThreads();
          }}
          onActivity={setPending}
          onMoveToEvent={event ? undefined : moveToEvent}
          suggestions={
            event ? ['When is this event?', 'Where is it?', 'What tasks are open?'] : undefined
          }
        />
      </div>
      <Modal
        open={removing !== null}
        title="Delete conversation?"
        onClose={() => setRemoving(null)}
      >
        <p>
          “{removing?.title}” and its messages are removed for good. Facts you taught the club stay
          in Review.
        </p>
        <ErrorNotice message={remove.error} />
        <div className="form-actions">
          <button className="button danger" disabled={remove.pending} onClick={confirmRemove}>
            Delete conversation
          </button>
          <button className="button" onClick={() => setRemoving(null)}>
            Keep it
          </button>
        </div>
      </Modal>
    </div>
  );
}
