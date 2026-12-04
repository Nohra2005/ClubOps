import { EmptyState, PageHeading, Resource } from '../components/ui';
import { useResource } from '../hooks';
import { useAdmin } from './AdminApp';
import { actionLabel, targetLabel, type ActivityRow } from './model';

export function ActivityList({ rows }: { rows: ActivityRow[] }) {
  return (
    <ul className="admin-activity">
      {rows.map((row) => (
        <li key={row.id} className="document-row">
          <div>
            <strong>{actionLabel(row.action)}</strong>
            <small>
              {targetLabel(row.target)}
              {row.reason ? ` · ${row.reason}` : ''}
            </small>
          </div>
          <time dateTime={row.at}>
            {new Date(row.at).toLocaleString('en-GB', {
              day: 'numeric',
              month: 'short',
              hour: '2-digit',
              minute: '2-digit',
            })}
          </time>
        </li>
      ))}
    </ul>
  );
}

export default function AdminActivity() {
  const { api } = useAdmin();
  const rows = useResource(() => api.adminActivity(), [api]);
  return (
    <>
      <PageHeading
        title="Activity"
        description="Every admin action, newest first. Only what was done and why; never club content."
      />
      <Resource loading={rows.loading} error={rows.error} retry={rows.reload}>
        <section className="panel">
          {rows.value?.length ? (
            <ActivityList rows={rows.value} />
          ) : (
            <EmptyState title="No admin actions yet" />
          )}
        </section>
      </Resource>
    </>
  );
}
