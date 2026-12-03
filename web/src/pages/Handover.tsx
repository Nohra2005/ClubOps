import { Link, useSearchParams } from 'react-router';
import { ArrowLeft, Download, Printer } from 'lucide-react';
import { useApp } from '../AppContext';
import { roleLabels, roles, type Role } from '../api/types';
import { ErrorNotice, PageHeading, Resource, SourceChip } from '../components/ui';
import { useResource } from '../hooks';
import { downloadText } from '../lib';
import { ClubMark } from '../components/ClubMark';

export default function Handover() {
  const { api, me } = useApp();
  const [search, setSearch] = useSearchParams();
  const requested = search.get('role') as Role;
  const role =
    roles.includes(requested) && requested !== 'adviser'
      ? requested
      : me.role === 'adviser'
        ? 'president'
        : me.role;
  const guide = useResource(() => api.handover(role), [api, role]);
  const interviews = useResource(
    () => (me.role === 'adviser' ? Promise.resolve([]) : api.handoverInterviews()),
    [api, me.role],
  );
  const overview = useResource(
    () =>
      me.role === 'adviser' ? Promise.resolve(null) : api.handoverOverview().catch(() => null),
    [api, me.role],
  );
  const mine = Array.isArray(overview.value?.roles)
    ? overview.value.roles.find((r) => r.role === role)
    : undefined;
  // Two officers can share one task role, so a role may have more than one interview.
  const ofRole = interviews.value?.filter((i) => i.role === role) ?? [];
  const own = ofRole.find(
    (i) => i.status === 'questions' && i.outgoing.member_id === me.user.member_id,
  );
  const openQuestions = ofRole.flatMap((interview) => [
    ...interview.open_questions,
    ...(interview.status === 'questions'
      ? interview.questions.map((q) => ({
          id: q.id,
          text: q.text,
          officer: interview.outgoing.name,
        }))
      : []),
  ]);
  const exportGuide = () => {
    if (!guide.value) return;
    const text = [
      `${me.club.name} · ${role === me.role ? (me.role_name ?? roleLabels[role]) : roleLabels[role]} handover`,
      ...guide.value.sections.flatMap((section) => [
        `\n${section.title.toUpperCase()}`,
        ...section.entries.map(
          (entry) =>
            `${entry.text}\n${(entry.sources ?? [entry.source]).map((source) => `Source: ${source.label}${source.quote ? `\nExcerpt: ${source.quote}` : ''}`).join('\n')}`,
        ),
      ]),
      ...(openQuestions.length
        ? [
            '\nSTILL OPEN FROM THE HANDOVER',
            ...openQuestions.map((q) => `${q.text}\nFrom ${q.officer}`),
          ]
        : []),
    ].join('\n\n');
    downloadText(`${me.club.id}-${role}-handover.txt`, text);
  };
  return (
    <>
      <Link className="back-link" to={me.role === 'president' ? '/settings/turnover' : '/events'}>
        <ArrowLeft size={14} />
        {me.role === 'president' ? 'Cabinet turnover' : 'Workspace'}
      </Link>
      <PageHeading title="Role reference" />
      <section className="handover-reference" aria-label="Role reference sources">
        <div className="club-print-heading">
          <ClubMark club={me.club} large />
          <strong>{me.club.name}</strong>
        </div>
        <header className="page-heading">
          <div>
            <h2>Approved knowledge</h2>
          </div>
          <div className="compact-actions">
            <button
              className="button"
              onClick={exportGuide}
              disabled={!guide.value || interviews.loading || Boolean(interviews.error)}
            >
              <Download size={13} /> Download text
            </button>
            <button className="button" onClick={() => window.print()} disabled={!guide.value}>
              <Printer size={13} /> Print / save PDF
            </button>
          </div>
        </header>
        <div className="turnover-reference-role">
          <label className="field">
            <span>Guide for</span>
            <select value={role} onChange={(e) => setSearch({ role: e.target.value })}>
              {roles
                .filter((r) => r !== 'adviser')
                .map((role) => (
                  <option key={role} value={role}>
                    {role === me.role ? (me.role_name ?? roleLabels[role]) : roleLabels[role]}
                  </option>
                ))}
            </select>
          </label>
        </div>
        <Resource loading={guide.loading} error={guide.error} retry={guide.reload}>
          {guide.value && (
            <>
              <div className="handover-guide handover-guide--reference">
                <div>
                  {guide.value.sections.map((section, i) => (
                    <section className="panel guide-section" key={section.title}>
                      <div className="guide-section-heading">
                        <span>{String(i + 1).padStart(2, '0')}</span>
                        <h2>{section.title}</h2>
                      </div>
                      {section.entries.length ? (
                        section.entries.map((entry, j) => (
                          <div className="guide-entry" key={j}>
                            <p>{entry.text}</p>
                            {(entry.sources ?? [entry.source]).map((source) => (
                              <SourceChip key={source.item_id} source={source} />
                            ))}
                          </div>
                        ))
                      ) : (
                        <p className="inline-note">
                          No approved information recorded for this part yet.
                        </p>
                      )}
                    </section>
                  ))}
                </div>
                <ErrorNotice
                  message={
                    interviews.error
                      ? 'The open handover questions could not be loaded. Your approved reference is still here.'
                      : undefined
                  }
                  retry={interviews.reload}
                />
                {mine && (
                  <section className="panel handover-open" aria-label="Moving to the next officer">
                    <h2>Moving to the next officer</h2>
                    <p>Open work assigned to this role. Change an owner on the event page.</p>
                    <ul>
                      {[...mine.approvals, ...mine.tasks].map((t) => (
                        <li key={t.task_id}>
                          <p>
                            <Link to={`/events/${encodeURIComponent(t.event_id)}`}>{t.title}</Link>
                          </p>
                          <span>
                            {mine.approvals.includes(t) ? 'Approval' : 'Task'} · {t.event} · due{' '}
                            {t.due}
                          </span>
                        </li>
                      ))}
                    </ul>
                    {!mine.tasks.length && !mine.approvals.length && (
                      <p className="inline-note">No open work is assigned to this role.</p>
                    )}
                    {mine.needs_interview && (
                      <p className="inline-note">
                        {mine.knowledge.count} approved facts recorded for this role
                        {mine.knowledge.expiring.length
                          ? `, ${mine.knowledge.expiring.length} expiring within 30 days`
                          : ''}
                        . Interview the outgoing officer.
                      </p>
                    )}
                  </section>
                )}
                {own && (
                  <p className="handover-answer-entry">
                    <Link
                      className="button primary"
                      to={`/handover/interview/${role}?member=${encodeURIComponent(me.user.member_id)}`}
                    >
                      Continue your handover
                    </Link>
                  </p>
                )}
                {openQuestions.length > 0 && (
                  <section
                    className="panel handover-open"
                    aria-label="Still open from the handover"
                  >
                    <h2>Still open from the handover</h2>
                    <p>
                      These questions were left for the next officer. They are not approved facts.
                    </p>
                    <ul>
                      {openQuestions.map((q) => (
                        <li key={`${q.officer}:${q.id}`}>
                          <p>{q.text}</p>
                          <span>From {q.officer}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}
              </div>
            </>
          )}
        </Resource>
      </section>
    </>
  );
}
