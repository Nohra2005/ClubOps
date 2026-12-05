import GoogleConnectionPanel from '../components/GoogleConnectionPanel';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { useApp } from '../AppContext';
import { ErrorNotice, FilterTabs, Modal, PageHeading, Resource } from '../components/ui';
import { AiActivity } from '../components/AiActivity';
import { PreviewNotice } from '../inbox/ForwardingPanel';
import { skipReasons } from '../inbox/preview';
import { describeSkip } from '../inbox/skip-reasons';
import { useInboxPreview } from '../inbox/useInboxPreview';
import { useAction } from '../hooks';
import { changeNotice, mailChanges, mergeMail, type MailRow } from '../inbox/mail-list';
import type { WaitingEmail } from '../inbox/http-metadata';
import './inbox-mail.css';

const POLL_MS = 30_000; // free: one Gmail list call, shared by all open pages on the server (20 s)
const STOP_AFTER_FAILURES = 3;
type Filter = 'all' | 'club' | 'other';

function MailItem({
  row,
  busy,
  blocked,
  done,
  onRead,
  onRelease,
}: {
  row: MailRow;
  busy: boolean;
  blocked: boolean;
  done: boolean;
  onRead: () => void;
  onRelease: () => void;
}) {
  const skip = row.state === 'skipped' ? describeSkip(row.reason ?? '') : undefined;
  const state = done ? 'read' : row.state;
  return (
    <article className="inbox-message mail-row" aria-label={row.subject || '(No subject)'}>
      <div className="mail-row-head">
        <h3>{row.subject || '(No subject)'}</h3>
        <span className="mail-row-chips">
          <span className={`status ${row.clubMail ? 'status-approved' : ''}`}>
            {row.clubMail ? 'Club mail' : 'Not club mail'}
          </span>
          <span
            className={`status ${state === 'ready' ? 'status-planned' : state === 'read' ? 'status-done' : ''}`}
          >
            {state === 'ready' ? 'Ready to read' : state === 'read' ? 'Read' : 'Skipped'}
          </span>
        </span>
      </div>
      {row.state !== 'skipped' && (
        <p>
          Received: {row.date || 'Not supplied'} · Forwarded by: {row.forwardedBy || 'Not supplied'}
        </p>
      )}
      {skip && (
        <>
          <p>{skip.sentence}</p>
          {skip.code && <p className="mail-row-code">Code: {skip.code}</p>}
        </>
      )}
      {state === 'read' && (
        <p>
          {done
            ? 'Read result already received. Check Review; no repeat read from this page.'
            : 'Read. New facts are in Knowledge; anything unusual waits in Review.'}
        </p>
      )}
      {state === 'ready' && (
        <button className="button small" disabled={busy || blocked} onClick={onRead}>
          {blocked ? 'Refresh before retrying' : 'Read this · costs money'}
        </button>
      )}
      {row.state === 'skipped' && row.reason === 'original_sender_not_osa' && (
        <button className="button small" disabled={busy} onClick={onRelease}>
          Read anyway
        </button>
      )}
    </article>
  );
}

function HttpInbox() {
  const { api, refresh } = useApp();
  const read = useAction();
  const release = useAction();
  const [rows, setRows] = useState<MailRow[]>();
  const [loadError, setLoadError] = useState<string>();
  const [loading, setLoading] = useState(true);
  const [historyMissing, setHistoryMissing] = useState(false);
  const [checking, setChecking] = useState(false);
  const [checkError, setCheckError] = useState<string>();
  const [checkedAt, setCheckedAt] = useState<Date>();
  const [paused, setPaused] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [filter, setFilter] = useState<Filter>('all');
  const [selected, setSelected] = useState<WaitingEmail>();
  const [completed, setCompleted] = useState<string[]>([]);
  const [unconfirmed, setUnconfirmed] = useState<{ id: string; snapshot?: MailRow[] }[]>([]);
  const [feedback, setFeedback] = useState<string>();
  const [reasons, setReasons] = useState<string[]>([]);
  const previous = useRef<MailRow[] | undefined>(undefined);
  const mine = useRef(new Set<string>());
  const failures = useRef(0);
  const busy = useRef(false);
  const blocked = (id: string) =>
    unconfirmed.some(
      (entry) => entry.id === id && (!rows || rows === entry.snapshot || loading || checking),
    );
  const load = useCallback(async () => {
    const [waiting, done, skipped] = await Promise.allSettled([
      api.inbox(),
      api.readInbox(),
      api.skippedInbox(),
    ]);
    if (waiting.status === 'rejected' || skipped.status === 'rejected') {
      const reason =
        waiting.status === 'rejected' ? waiting.reason : (skipped as PromiseRejectedResult).reason;
      setLoadError(
        reason instanceof Error ? reason.message : 'Something went wrong. Please try again.',
      );
      setLoading(false);
      return;
    }
    setHistoryMissing(done.status === 'rejected');
    const next = mergeMail(
      waiting.value,
      done.status === 'fulfilled' ? done.value : [],
      skipped.value,
    );
    const changes = mailChanges(previous.current, next);
    changes.nowRead = changes.nowRead.filter((row) => !mine.current.has(row.id));
    previous.current = next;
    const text = changeNotice(changes);
    if (text) setNotice(text);
    setRows(next);
    setLoadError(undefined);
    setLoading(false);
  }, [api]);
  /** Ask Gmail for new mail (free), then reload the list. A click always checks; the timer shares a server check. */
  const check = useCallback(
    async (auto: boolean) => {
      if (busy.current) return;
      busy.current = true;
      setChecking(true);
      try {
        await api.fetchInbox(auto);
        failures.current = 0;
        setCheckError(undefined);
        setPaused(false);
      } catch (error) {
        failures.current += 1;
        setCheckError(error instanceof Error ? error.message : 'Could not check for new email.');
        if (auto && failures.current >= STOP_AFTER_FAILURES) setPaused(true);
      }
      await load();
      setCheckedAt(new Date());
      setChecking(false);
      busy.current = false;
    },
    [api, load],
  );
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible' && !read.pending) void check(true);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [check, paused, read.pending]);
  async function readAnyway(id: string) {
    const result = await release.run(() => api.allowInbox(id));
    if (!result.ok) return;
    setFeedback('Released. It is now ready to read; nothing has been read yet.');
    await load();
  }
  async function confirmRead() {
    if (!selected) return;
    const message = selected;
    const result = await read.run(async () => {
      try {
        return await api.captureInbox(message.id);
      } catch (error) {
        setUnconfirmed((old) => [
          ...old.filter((entry) => entry.id !== message.id),
          { id: message.id, snapshot: rows },
        ]);
        throw error;
      }
    });
    if (!result.ok) return;
    mine.current.add(message.id);
    const cards = new Set(result.value.proposals).size;
    setCompleted((old) => [...new Set([...old, message.id])]);
    setUnconfirmed((old) => old.filter((entry) => entry.id !== message.id));
    const added = new Set(result.value.applied ?? []).size;
    setFeedback(
      added
        ? `Read result received. ${added} new fact(s) added to Knowledge. ${cards} change(s) to existing rules or odd cases wait in Review for your check.`
        : cards
          ? `Read result received. ${cards} Review card(s) proposed; none approved.`
          : 'Read result received. No facts were proposed; no fact was approved.',
    );
    setReasons(result.value.skipped);
    setSelected(undefined);
    await load();
    refresh();
  }
  const club = rows?.filter((row) => row.clubMail).length ?? 0;
  const shown = rows?.filter((row) =>
    filter === 'all' ? true : filter === 'club' ? row.clubMail : !row.clubMail,
  );
  return (
    <>
      <GoogleConnectionPanel service="gmail" />
      <p className="notice">
        Checking for new email is free and happens by itself every 30 seconds while this page is
        open. An AI read starts only after a separate confirmation and may cost money.
      </p>
      {notice && (
        <p className="notice" role="status">
          {notice} <Link to="/review">Check Review →</Link>{' '}
          <button className="text-button" onClick={() => setNotice(undefined)}>
            Dismiss
          </button>
        </p>
      )}
      {feedback && <p role="status">{feedback}</p>}
      {reasons.length > 0 && (
        <ul>
          {reasons.map((reason, index) => (
            <li key={index}>{reason}</li>
          ))}
        </ul>
      )}
      {!selected && <ErrorNotice message={read.error} />}
      <section className="panel" aria-label="Email">
        <div className="panel-header">
          <div>
            <h2>Email</h2>
            <p className="inline-note">
              Newest first.{' '}
              {checkedAt
                ? `Last checked ${checkedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.`
                : 'Not checked since you opened this page.'}
              {paused && ' Automatic checking paused; use Refresh.'}
            </p>
          </div>
          <button
            className="button small primary"
            disabled={checking || read.pending}
            onClick={() => void check(false)}
          >
            {checking ? 'Checking…' : 'Refresh'}
          </button>
        </div>
        {checkError && !loadError && <ErrorNotice message={checkError} />}
        {historyMissing && (
          <p className="inline-note">The list of already-read email could not be loaded.</p>
        )}
        <Resource loading={loading} error={loadError} retry={() => void load()}>
          <FilterTabs
            label="Show email"
            value={filter}
            onChange={setFilter}
            options={[
              { value: 'all', label: 'All', count: rows?.length ?? 0 },
              { value: 'club', label: 'Club mail', count: club },
              { value: 'other', label: 'Not club mail', count: (rows?.length ?? 0) - club },
            ]}
          />
          {shown?.length === 0 && <p>No email here yet.</p>}
          <ErrorNotice message={release.error} />
          <div className="inbox-message-list">
            {shown?.map((row) => (
              <MailItem
                key={row.id}
                row={row}
                busy={read.pending || release.pending}
                blocked={blocked(row.id)}
                done={completed.includes(row.id)}
                onRead={() => {
                  read.clearError();
                  setSelected({
                    id: row.id,
                    subject: row.subject,
                    date: row.date,
                    forwarded_by: row.forwardedBy,
                  });
                }}
                onRelease={() => void readAnyway(row.id)}
              />
            ))}
          </div>
        </Resource>
        <div className="mail-links">
          <Link className="text-button" to="/settings#forwarding">
            Check forwarding setup →
          </Link>
          <Link className="text-button" to="/review">
            Check Review →
          </Link>
        </div>
      </section>
      <Modal
        open={Boolean(selected)}
        title="Read this email with AI?"
        onClose={() => {
          if (!read.pending) setSelected(undefined);
        }}
      >
        <p>{selected?.subject || '(No subject)'}</p>
        <p>
          This starts a paid AI read. No price estimate is available. Any proposed facts go to
          Review; this does not approve them.
        </p>
        <p>
          If the result is not confirmed, refresh Inbox and check Review before choosing another
          paid attempt. Refreshing does not read the email.
        </p>
        <ErrorNotice message={read.error} />
        {read.pending && <AiActivity label="Reading the email…" />}
        <div className="form-actions">
          <button
            className="button primary"
            disabled={read.pending || !selected || blocked(selected.id)}
            onClick={confirmRead}
          >
            {read.pending ? 'Reading…' : 'Confirm paid read'}
          </button>
          <button className="button" disabled={read.pending} onClick={() => setSelected(undefined)}>
            Cancel
          </button>
        </div>
      </Modal>
    </>
  );
}

function DemoInbox() {
  const { state, dispatch, canEdit } = useInboxPreview();
  const [selected, setSelected] = useState<string[]>([]);
  const readable = state.messages.filter((message) =>
    ['waiting', 'failed'].includes(message.status),
  );
  const failed = state.messages.filter((message) => message.status === 'failed').length;
  const completed = state.messages.filter((message) => message.status === 'read').length;
  return (
    <>
      <PreviewNotice />
      <section className="panel" aria-label="Waiting email">
        <div className="panel-header">
          <div>
            <h2>Waiting email</h2>
            <p>Fetching and sender checks are free. AI reads only after you confirm.</p>
          </div>
        </div>
        <p>
          Connection: <strong>{state.connection}</strong>.{' '}
          <Link to="/settings#forwarding">Check forwarding and connections →</Link>
        </p>
        <p className="inline-note">
          The two waiting samples represent messages that already passed server sender checks. They
          are independent of the verification practice in Settings. No private sender allowlist is
          displayed.
        </p>
        {canEdit && (
          <details className="preview-scenarios">
            <summary>Demo read outcomes</summary>
            <label className="field">
              <span>Next simulated read result</span>
              <select
                value={state.outcome}
                onChange={(e) =>
                  dispatch({ type: 'outcome', value: e.target.value as typeof state.outcome })
                }
              >
                <option value="success">All selected reads succeed</option>
                <option value="partial">Second sample fails; others succeed</option>
                <option value="failed">All selected reads fail</option>
              </select>
            </label>
          </details>
        )}
        {canEdit && readable.length > 0 && (
          <div className="form-actions">
            <button
              className="button small primary"
              disabled={state.connection !== 'connected'}
              onClick={() => setSelected(readable.map((message) => message.id))}
            >
              Read waiting email · costs money
            </button>
          </div>
        )}
        {state.connection !== 'connected' && (
          <p className="notice warning">
            Nothing can be read until the president connects or reconnects the inbox.
          </p>
        )}
        <div className="inbox-message-list">
          {state.messages.map((message) => (
            <article className="inbox-message" key={message.id} aria-label={message.subject}>
              <h3>{message.subject}</h3>
              <p>
                {message.received} · <strong>{message.status}</strong>
              </p>
              {message.reason && <p>{skipReasons[message.reason]}</p>}
              {message.status === 'read' && (
                <p>Sample fact proposed for Review. No fact approved; no second paid read.</p>
              )}
              {message.status === 'failed' && (
                <p role="status">
                  Read failed. Other successful messages are kept. Retry only this message when
                  ready.
                </p>
              )}
              {canEdit && ['waiting', 'failed'].includes(message.status) && (
                <button
                  className="button small"
                  disabled={state.connection !== 'connected'}
                  onClick={() => setSelected([message.id])}
                >
                  {message.status === 'failed'
                    ? 'Retry this read · costs money'
                    : 'Read this · costs money'}
                </button>
              )}
            </article>
          ))}
        </div>
        <p role="status">
          {completed} read · {failed} failed · {state.proposed} sample facts proposed, none
          approved.
        </p>
        <ErrorNotice message={state.error} />
        <Link className="text-button" to="/review">
          Review knowledge separately →
        </Link>
      </section>
      <Modal
        open={selected.length > 0}
        title="Read selected email?"
        onClose={() => setSelected([])}
      >
        <p>
          In the live flow, this calls AI and costs money. No charge estimate is available yet.
          Successful messages are not read again on retry.
        </p>
        <p>
          <strong>This is a synthetic preview:</strong> confirming simulates {selected.length}{' '}
          selected read{selected.length === 1 ? '' : 's'}. It makes no model call or payment and
          approves no fact.
        </p>
        <div className="form-actions">
          <button
            className="button primary"
            onClick={() => {
              dispatch({ type: 'read', ids: selected });
              setSelected([]);
            }}
          >
            Confirm simulated read
          </button>
          <button className="button" onClick={() => setSelected([])}>
            Cancel
          </button>
        </div>
      </Modal>
    </>
  );
}
export default function Inbox() {
  const { api, hasFeature, me } = useApp();
  return (
    <>
      <PageHeading title="Inbox" />
      {api.mode === 'demo' ? (
        <DemoInbox />
      ) : hasFeature('inbox') ? (
        <HttpInbox key={`${me.club.id}:${me.user.member_id}`} />
      ) : (
        <section className="panel">
          <h2>
            {me.role === 'adviser' ? 'Inbox is for cabinet members.' : 'Inbox access is restricted'}
          </h2>
          <p>Ask your president if your role needs inbox access.</p>
        </section>
      )}
    </>
  );
}
