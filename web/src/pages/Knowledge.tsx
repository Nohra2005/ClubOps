import SectionTabs from '../components/SectionTabs';
import FactValidity, { FactEndDateWarning } from '../knowledge/FactValidity';
import DocumentActions from '../components/DocumentActions';
import { Linkified } from '../components/Linkified';
import { useLayoutEffect, useRef, useState } from 'react';
import '../knowledge/knowledge-motion.css';
import { Link, useLocation, useParams, useSearchParams } from 'react-router';
import {
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  Edit3,
  FileText,
  Search,
  ShieldCheck,
  Undo2,
  Upload,
} from 'lucide-react';
import { useApp } from '../AppContext';
import { originalUrl } from '../api/client';
import type { ContactSection, KnowledgeItem, KnowledgeTab, Source } from '../api/types';
import {
  PageHeading,
  EmptyState,
  ErrorNotice,
  Modal,
  Resource,
  SourceChip,
  StatusBadge,
} from '../components/ui';
import { useAction, useResource } from '../hooks';
import { formatDate, sourceReturn } from '../lib';
import RestoreFact from '../knowledge/RestoreFact';
import { RuleScopeField, SHOWS_UP, scopeEdit, type RuleScope } from '../knowledge/RuleScope';
import { LimitedTextarea } from '../components/LimitedTextarea';

const tabs: { value: KnowledgeTab; label: string }[] = [
  { value: 'rules', label: 'AUB rules' },
  { value: 'tips', label: 'Club tips' },
  { value: 'documents', label: 'Documents' },
  { value: 'contacts', label: 'Contacts' },
];
/** One Contacts tab, in these sections (F-605). */
const contactSections: { value: ContactSection; label: string }[] = [
  { value: 'aub', label: 'AUB contacts' },
  { value: 'sponsors', label: 'Sponsors' },
  { value: 'organisations', label: 'NGOs, other clubs and organisations' },
  { value: 'vendors', label: 'Vendors and venues' },
  { value: 'other', label: 'Other' },
];
function knowledgeTab(raw: string | null, query: string): KnowledgeTab | '' {
  if (raw === 'sponsors') return 'contacts'; // old links to the Sponsors tab (F-605)
  return (raw ?? (query ? '' : 'rules')) as KnowledgeTab | '';
}
function KnowledgeRow({ item }: { item: KnowledgeItem }) {
  const { canEdit, api } = useApp();
  // A saved document opens the file itself in a new tab. Rows with no file keep the details page.
  const fileUrl = item.tab === 'documents' && item.download_url ? originalUrl(item.item_id) : null;
  return (
    <article className="knowledge-row">
      <span className={`knowledge-icon knowledge-${item.tab}`}>
        {item.tab === 'rules' ? (
          <ShieldCheck size={18} />
        ) : item.tab === 'documents' ? (
          <FileText size={18} />
        ) : (
          <BookOpen size={18} />
        )}
      </span>
      <div className="knowledge-main">
        {fileUrl ? (
          <a href={fileUrl} target="_blank" rel="noopener noreferrer">
            <h3>{item.title}</h3>
          </a>
        ) : (
          <Link to={`/knowledge/${encodeURIComponent(item.item_id)}`}>
            <h3>{item.title}</h3>
          </Link>
        )}
        <p>
          <Linkified text={item.statement} />
        </p>
        {item.tab === 'rules' && (
          <div className="rule-details">
            <span>
              <strong>When</strong> {item.triggers ?? 'Check the source'}
            </span>
            <span>
              <strong>Needs</strong> {item.requirements ?? 'Confirm with the responsible office'}
            </span>
            {item.lead_time_days && (
              <span>
                <strong>Lead time</strong> {item.lead_time_days} days
              </span>
            )}
            {item.applies_to !== undefined && (
              <span>
                <strong>Shows up</strong> {SHOWS_UP[item.applies_to ?? 'event']}
              </span>
            )}
          </div>
        )}
        {item.contact && (
          <p className="contact-line">
            {[item.contact.name, item.contact.role, item.contact.office]
              .filter((part, i, all) => part && all.indexOf(part) === i)
              .join(' · ')}
            {canEdit && item.contact.email && <> · {item.contact.email}</>}
            {canEdit && item.contact.phone && <> · {item.contact.phone}</>}
          </p>
        )}
        {item.tab === 'documents' && item.uploaded_at && (
          <p className="contact-line">
            Uploaded {formatDate(item.uploaded_at)}
            {item.uploaded_by && <> by {item.uploaded_by}</>}
            {fileUrl && (
              <>
                {' · '}
                <Link to={`/knowledge/${encodeURIComponent(item.item_id)}`}>Details</Link>
              </>
            )}
          </p>
        )}
        {item.tab === 'documents' && item.learned && item.learned.length > 0 && (
          <p className="contact-line">
            Learned:{' '}
            {item.learned.map((fact, i) => (
              <span key={fact.item_id}>
                {i > 0 && ', '}
                <Link to={`/knowledge/${encodeURIComponent(fact.item_id)}`}>{fact.title}</Link>
              </span>
            ))}
          </p>
        )}
        {item.offers && (
          <p className="contact-line">
            {item.offers} · Last event: {item.last_event ?? 'Not recorded'}
          </p>
        )}
        {item.tab !== 'documents' && (
          // A document is its own source: its row opens the file, so no source chip (D-409).
          <div className="source-list">
            {item.sources.slice(0, 1).map((source) => (
              <SourceChip key={source.item_id} source={source} />
            ))}
            <span className="source-note">
              {item.sources.length} {item.sources.length === 1 ? 'source' : 'sources'}
            </span>
          </div>
        )}
      </div>
      <div className="knowledge-meta">
        <div className="knowledge-status-line">
          <StatusBadge status={item.status} />
          <FactEndDateWarning validTo={item.valid_to} text={item.statement} />
        </div>
        {api.mode === 'http' && (
          <span>
            {item.scope === 'aub' ? 'AUB-wide' : 'Club-only'}
            {item.status === 'may_be_outdated' ? ' · End date passed' : ''}
          </span>
        )}
        <span>Checked {formatDate(item.last_checked)}</span>
        <FactValidity validTo={item.valid_to} text={item.statement} showWarning={false} />
        {item.year && <small>{item.year}</small>}
      </div>
      {fileUrl ? (
        <a
          className="icon-button knowledge-open"
          aria-label={`Open ${item.title}`}
          href={fileUrl}
          target="_blank"
          rel="noopener noreferrer"
        >
          <ArrowUpRight size={16} />
        </a>
      ) : (
        <Link
          className="icon-button knowledge-open"
          aria-label={`Open ${item.title}`}
          to={`/knowledge/${encodeURIComponent(item.item_id)}`}
        >
          <ArrowUpRight size={16} />
        </Link>
      )}
    </article>
  );
}

export default function Knowledge() {
  const { api, isPresident } = useApp();
  const [params, setParams] = useSearchParams();
  const query = params.get('q') ?? '';
  const tab = knowledgeTab(params.get('tab'), query);
  const result = useResource(() => api.knowledge(tab, query), [api, tab, query]);
  const [lifetime, setLifetime] = useState<'current' | 'archive'>('current');
  const resultsPanel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = resultsPanel.current;
    if (!element || result.loading) return;
    const measure = () =>
      element.style.setProperty('--knowledge-height', `${element.offsetHeight}px`);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [result.loading, tab, query, lifetime]);
  const records = (result.value ?? []).filter(
    (item) =>
      api.mode === 'demo' ||
      (lifetime === 'current' ? item.status === 'current' : item.status !== 'current'),
  );
  return (
    <>
      <PageHeading
        title="Knowledge"
        action={
          <div className="compact-actions">
            <Link to="/handover" className="text-button">
              Role references
            </Link>
            {isPresident && (
              <Link to="/chat" className="button">
                <Upload size={14} /> Upload a document
              </Link>
            )}
          </div>
        }
      />
      <div className="knowledge-search">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const text = String(new FormData(e.currentTarget).get('query') ?? '').trim();
            setParams({ ...(tab ? { tab } : {}), ...(text ? { q: text } : {}) });
          }}
        >
          <Search size={17} />
          <label className="sr-only" htmlFor="knowledge-query">
            Search approved knowledge
          </label>
          <input
            id="knowledge-query"
            name="query"
            key={query}
            defaultValue={query}
            placeholder="Find a rule, a lesson, a contact…"
          />
          <button className="button small">Search</button>
        </form>
        <span>Plain search. No AI call.</span>
      </div>
      <SectionTabs
        value={tab}
        label="Knowledge categories"
        onChange={(tab) => setParams({ tab, ...(query ? { q: query } : {}) })}
        options={[...(query ? [{ value: '' as const, label: 'All results' }] : []), ...tabs]}
      />
      {api.mode === 'http' && (
        <>
          <SectionTabs
            label="Knowledge lifetime"
            value={lifetime}
            onChange={setLifetime}
            options={[
              { value: 'current' as const, label: 'Current knowledge' },
              { value: 'archive' as const, label: 'Archive' },
            ]}
          />
          {lifetime === 'archive' && (
            <p>
              Expired and retired facts are kept for reference, not current planning. Presidents can
              restore eligible expired club facts.
            </p>
          )}
        </>
      )}
      <div ref={resultsPanel} className="knowledge-results" aria-busy={result.loading}>
        <Resource loading={result.loading} error={result.error} retry={result.reload}>
          <div className="knowledge-content" key={`${tab}:${query}:${lifetime}`}>
            {records.length ? (
              <section className="panel knowledge-panel">
                <div className="panel-header">
                  <h2>{tab ? tabs.find((t) => t.value === tab)?.label : 'Search results'}</h2>
                  <span className="source-note">
                    {records.length} records{query ? ` matching “${query}”` : ''}
                  </span>
                </div>
                {tab === 'contacts'
                  ? contactSections.map((section) => {
                      const rows = records.filter(
                        (item) => (item.section ?? 'other') === section.value,
                      );
                      return rows.length ? (
                        <section key={section.value} aria-label={section.label}>
                          <h3 className="knowledge-section-title">{section.label}</h3>
                          {rows.map((item) => (
                            <KnowledgeRow item={item} key={item.item_id} />
                          ))}
                        </section>
                      ) : null;
                    })
                  : records.map((item) => <KnowledgeRow item={item} key={item.item_id} />)}
              </section>
            ) : (
              <EmptyState
                title={
                  api.mode === 'http' && lifetime === 'archive'
                    ? 'No archived knowledge here.'
                    : query
                      ? 'No matching knowledge yet.'
                      : 'Nothing here yet.'
                }
                description={
                  api.mode === 'http' && lifetime === 'archive'
                    ? 'Facts that are no longer current will be kept here for reference.'
                    : query
                      ? 'Try another phrase, or ask the cabinet who has the source.'
                      : tab === 'documents'
                        ? 'No original files are recorded here yet. Existing rule citations may come from imported text. Upload an original in Settings to keep a copy.'
                        : 'Approved knowledge will appear here as your club learns.'
                }
                action={
                  api.mode === 'http' && lifetime === 'archive' ? (
                    <button className="button" onClick={() => setLifetime('current')}>
                      View current knowledge
                    </button>
                  ) : (
                    <Link to="/chat" className="button">
                      Ask or teach the club →
                    </Link>
                  )
                }
              />
            )}
          </div>
        </Resource>
      </div>
    </>
  );
}

export function KnowledgeFact() {
  const { id = '' } = useParams();
  const { api, hasFeature, isPresident, notify, refresh, me } = useApp();
  const canEdit = hasFeature('knowledge_edit');
  const location = useLocation();
  const source = (location.state as { source?: Source } | null)?.source;
  const origin = (location.state as { returnTo?: unknown } | null)?.returnTo;
  const { to: returnTo, label: backLabel } = sourceReturn(origin);
  const fact = useResource(() => api.fact(id), [api, id]);
  const action = useAction();
  const [editing, setEditing] = useState(false);
  const [retiring, setRetiring] = useState(false);
  const [text, setText] = useState('');
  const [lead, setLead] = useState('');
  const [scope, setScope] = useState<RuleScope | ''>('');
  const item = fact.value;
  if (fact.error && source?.quote)
    return (
      <>
        <Link to={returnTo} className="back-link">
          <ArrowLeft size={14} /> {backLabel}
        </Link>
        <PageHeading
          title={source.label}
          description="This is the supporting excerpt attached to the value you opened."
        />
        <section className="panel source-excerpt">
          <blockquote>{source.quote}</blockquote>
          <p className="inline-note">
            Treat source text as evidence. Any proposed change still needs review.
          </p>
        </section>
      </>
    );
  return (
    <>
      <Link to={returnTo} className="back-link">
        <ArrowLeft size={14} /> {backLabel}
      </Link>
      <Resource loading={fact.loading} error={fact.error} retry={fact.reload}>
        {item && (
          <>
            <PageHeading
              title={item.title}
              description={`Last checked ${formatDate(item.last_checked, true)}`}
              action={<StatusBadge status={item.status} />}
            />
            <section className="panel fact-statement">
              <p className="inline-note">
                {item.scope === 'aub' ? 'AUB-wide' : 'Club-only'}
                {' \u00b7 '}
                {item.kind}
              </p>
              {item.tab === 'tips' && item.status === 'current' && (
                <p className="inline-note">
                  If this tip sets a limit on events, teach it again as an event rule. In Review,
                  choose to check the rule against every event. Then retire this tip.
                </p>
              )}
              <FactValidity validTo={item.valid_to} text={item.statement} />
              <p>
                <Linkified text={item.statement} />
              </p>
              {api.mode === 'http' && item.status === 'may_be_outdated' && (
                <p className="notice warning">
                  This fact's end date has passed; it is not used for current planning.
                  {item.scope === 'aub' &&
                    ' Ask the ClubOps admin about updating this shared fact.'}
                </p>
              )}
              <RestoreFact
                key={`${me.club.id}:${me.user.member_id}:${me.role}:${item.item_id}:${item.status}`}
                item={item}
                onReload={() => {
                  fact.reload();
                  refresh();
                }}
              />
              {item.contact && (
                <div className="fact-contact">
                  <h3>{item.contact.name}</h3>
                  <p>
                    {item.contact.role} · {item.contact.office}
                  </p>
                  {me.role !== 'adviser' ? (
                    <>
                      <p>
                        {item.contact.email && (
                          <a href={`mailto:${item.contact.email}`}>{item.contact.email}</a>
                        )}
                      </p>
                      <p>{item.contact.phone}</p>
                    </>
                  ) : (
                    <p className="inline-note">
                      Contact details are available to cabinet members only.
                    </p>
                  )}
                </div>
              )}
              {item.tab === 'documents' && (
                <div className="fact-contact">
                  <DocumentActions item={item} reload={fact.reload} />
                  <p>
                    {item.uploaded_at && <>Uploaded {formatDate(item.uploaded_at, true)}</>}
                    {item.uploaded_by && <> by {item.uploaded_by}</>}
                  </p>
                  <h3>Facts learned from this file</h3>
                  {item.learned?.length ? (
                    <ul>
                      {item.learned.map((fact) => (
                        <li key={fact.item_id}>
                          <Link to={`/knowledge/${encodeURIComponent(fact.item_id)}`}>
                            {fact.title}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="inline-note">
                      None approved yet. Facts found in it wait in Review until someone approves
                      them.
                    </p>
                  )}
                </div>
              )}
              {item.auto && (
                <p className="inline-note">
                  Added automatically from a trusted OSA e-mail. Check it, then edit or undo it if
                  it is wrong.
                </p>
              )}
              {canEdit && item.tab !== 'documents' && (
                <div className="form-actions">
                  {item.status !== 'retired' && (
                    <button
                      className="button"
                      onClick={() => {
                        setText(item.statement);
                        setLead(
                          item.lead_time_days === undefined ? '' : String(item.lead_time_days),
                        );
                        setScope(item.applies_to ?? '');
                        setEditing(true);
                      }}
                    >
                      <Edit3 size={13} /> Edit
                    </button>
                  )}
                  {item.history.length > 1 && (
                    <button
                      className="button"
                      disabled={action.pending}
                      onClick={async () => {
                        const result = await action.run(() => api.undoFact(id));
                        if (result.ok) {
                          fact.reload();
                          refresh();
                          notify(
                            'Went back to the previous version. Nothing is lost from history.',
                          );
                        }
                      }}
                    >
                      <Undo2 size={13} /> Undo last change
                    </button>
                  )}
                  {item.status !== 'retired' &&
                    (item.scope !== 'aub' || isPresident || item.auto) && (
                      <button className="text-button muted" onClick={() => setRetiring(true)}>
                        Retire
                      </button>
                    )}
                </div>
              )}
            </section>
            <div className="fact-columns">
              <section className="panel">
                <h2>Where it came from</h2>
                {item.sources.map((source, i) => (
                  <div className="fact-source" key={i}>
                    <span className="source-label">
                      <FileText size={14} />
                      {source.label}
                    </span>
                    {source.quote ? (
                      <blockquote>{source.quote}</blockquote>
                    ) : (
                      <p className="inline-note">No excerpt was attached to this source.</p>
                    )}
                  </div>
                ))}
                <h3 className="used-in-title">Used in these events</h3>
                {item.used_in.length ? (
                  item.used_in.map((event) => (
                    <Link
                      className="text-button"
                      key={event.event_id}
                      to={`/events/${event.event_id}`}
                    >
                      {event.title}
                      <ArrowUpRight size={13} />
                    </Link>
                  ))
                ) : (
                  <p className="inline-note">No event references recorded yet.</p>
                )}
              </section>
              <section className="panel">
                <h2>History</h2>
                {item.history.length ? (
                  <ol className="history-list">
                    {item.history.map((row, i) => (
                      <li key={i}>
                        <span>{formatDate(row.date, true)}</span>
                        <strong>{row.description}</strong>
                        <small>{row.actor}</small>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="inline-note">No edits recorded.</p>
                )}
              </section>
            </div>
            <Modal open={editing} title="Edit this fact" onClose={() => setEditing(false)}>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  const leadChanged =
                    lead !== '' &&
                    Number(lead) !== item.lead_time_days &&
                    item.lead_time_days !== undefined;
                  const result = await action.run(() =>
                    api.suggestEdit(
                      id,
                      text,
                      leadChanged ? Number(lead) : undefined,
                      item.applies_to === undefined ? undefined : scopeEdit(scope, item.applies_to),
                    ),
                  );
                  if (result.ok) {
                    notify(
                      'Fact updated. The old version stays in history, and you can undo the change.',
                    );
                    fact.reload();
                    setEditing(false);
                    refresh();
                  }
                }}
              >
                <p>
                  Your change applies at once. The old version stays in history, and you can undo
                  the change.
                </p>
                <label className="field">
                  <span>Statement</span>
                  <LimitedTextarea
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    rows={6}
                    required
                    maxLength={2000}
                  />
                </label>
                {item.lead_time_days !== undefined && (
                  <label className="field">
                    <span>Notice period (days)</span>
                    <input
                      type="number"
                      min={0}
                      max={365}
                      value={lead}
                      onChange={(e) => setLead(e.target.value)}
                    />
                    <span className="inline-note">
                      The planner enforces this number. Changing the words alone does not change it.
                    </span>
                  </label>
                )}
                {item.applies_to !== undefined && (
                  <RuleScopeField
                    value={scope}
                    guessed={item.applies_to}
                    disabled={action.pending}
                    onChange={setScope}
                  />
                )}
                <ErrorNotice message={action.error} />
                <div className="form-actions">
                  <button className="button primary" disabled={action.pending || !text.trim()}>
                    Save change
                  </button>
                  <button className="button" type="button" onClick={() => setEditing(false)}>
                    Cancel
                  </button>
                </div>
              </form>
            </Modal>
            <Modal open={retiring} title="Retire this fact?" onClose={() => setRetiring(false)}>
              <p>
                It will stop appearing as current knowledge. Its sources and history stay available,
                and you can undo it.
              </p>
              <ErrorNotice message={action.error} />
              <div className="form-actions">
                <button
                  className="button danger"
                  disabled={action.pending}
                  onClick={async () => {
                    const result = await action.run(() => api.retire(id));
                    if (result.ok) {
                      setRetiring(false);
                      fact.reload();
                      refresh();
                      notify('Fact retired. History is retained, and you can undo it.');
                    }
                  }}
                >
                  Retire fact
                </button>
                <button className="button" onClick={() => setRetiring(false)}>
                  Cancel
                </button>
              </div>
            </Modal>
          </>
        )}
      </Resource>
    </>
  );
}
