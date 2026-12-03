import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { useApp } from '../AppContext';
import { roleLabels } from '../api/types';
import { ErrorNotice, Resource } from '../components/ui';
import { AiActivity } from '../components/AiActivity';
import { useAction, useResource } from '../hooks';

export default function StartHandovers({ termId }: { termId: string }) {
  const { api, me } = useApp();
  const navigate = useNavigate();
  const members = useResource(() => api.cabinet(), [api]);
  const interviews = useResource(() => api.handoverInterviews(), [api, termId]);
  const action = useAction();
  const [starting, setStarting] = useState('');
  const [uncertain, setUncertain] = useState(false);
  return (
    <section className="panel outgoing-handovers" aria-label="Outgoing cabinet handovers">
      <header>
        <h2>What should the next cabinet know?</h2>
        <p>
          Ask each outgoing officer for the practical things only they know. Their answers go to
          Review.
        </p>
      </header>
      <Resource
        loading={members.loading || interviews.loading}
        error={members.error || interviews.error}
        retry={() => {
          members.reload();
          interviews.reload();
        }}
      >
        <ul className="handover-officers">
          {members.value
            ?.filter((m) => m.role !== 'adviser')
            .map((member) => {
              const interview = interviews.value?.find(
                (i) => i.role === member.role && (i.term_id === termId || i.status !== 'done'),
              );
              return (
                <li key={member.member_id}>
                  <div>
                    <strong>
                      {member.name} <span>{roleLabels[member.role]}</span>
                    </strong>
                    <p>
                      {interview
                        ? interview.status === 'done'
                          ? `${interview.answered_count} answers sent · ${interview.open_questions.length} left open`
                          : `Questions ready for ${interview.outgoing.name}`
                        : `We'll ask ${member.name} a few questions about what only they know.`}
                    </p>
                  </div>
                  {interview ? (
                    <Link className="button" to={`/handover/interview/${member.role}`}>
                      Open handover<span className="sr-only"> for {member.name}</span>
                    </Link>
                  ) : (
                    <button
                      className="button primary"
                      disabled={action.pending || uncertain}
                      onClick={async () => {
                        setStarting(member.member_id);
                        const result = await action.run(() =>
                          api.startHandover(member.role, member.member_id, me.club.id),
                        );
                        if (result.ok) navigate(`/handover/interview/${member.role}`);
                        else {
                          setUncertain(true);
                          interviews.reload();
                        }
                        setStarting('');
                      }}
                    >
                      {starting === member.member_id ? 'Preparing…' : 'Start handover'}
                      <span className="sr-only">
                        {' '}
                        for {member.name}, {roleLabels[member.role]}
                      </span>
                    </button>
                  )}
                </li>
              );
            })}
        </ul>
      </Resource>
      {action.pending && <AiActivity label="Preparing the handover questions…" />}
      <ErrorNotice
        message={action.error}
        retry={async () => {
          const result = await action.run(() => api.handoverInterviews());
          if (result.ok) {
            setUncertain(false);
            action.clearError();
            interviews.reload();
          }
        }}
        retryLabel="Check saved handovers"
      />
    </section>
  );
}
