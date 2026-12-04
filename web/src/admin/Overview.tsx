import { Link } from 'react-router';
import { ArrowRight } from 'lucide-react';
import { EmptyState, PageHeading, Resource } from '../components/ui';
import { useResource } from '../hooks';
import { Stat, useAdmin } from './AdminApp';
import { ActivityList } from './Activity';

export default function AdminOverview() {
  const { api } = useAdmin();
  const overview = useResource(() => api.adminOverview(), [api]);
  const counts = overview.value?.counts;
  return (
    <>
      <PageHeading
        title="Overview"
        description="Every club on ClubOps, the requests waiting for you, and what was done lately."
      />
      <Resource loading={overview.loading} error={overview.error} retry={overview.reload}>
        {counts && (
          <>
            <div className="admin-stats">
              <Stat label="Waiting requests" value={counts.pending_requests} to="/admin/requests" />
              <Stat label="Active clubs" value={counts.active_clubs} to="/admin/clubs" />
              <Stat
                label="Past clubs"
                value={counts.archived_clubs}
                to="/admin/clubs?status=archived"
              />
              <Stat label="Cabinet accounts" value={counts.cabinet_accounts} to="/admin/clubs" />
            </div>
            <section className="panel">
              <div className="panel-header">
                <h2>Recent activity</h2>
                <Link className="text-button" to="/admin/activity">
                  All activity <ArrowRight size={14} />
                </Link>
              </div>
              {overview.value?.recent.length ? (
                <ActivityList rows={overview.value.recent} />
              ) : (
                <EmptyState
                  title="Nothing yet"
                  description="Your decisions and changes appear here."
                />
              )}
            </section>
          </>
        )}
      </Resource>
    </>
  );
}
