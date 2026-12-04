import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { Search } from 'lucide-react';
import { EmptyState, FilterTabs, PageHeading, Resource } from '../components/ui';
import { useResource } from '../hooks';
import { useAdmin } from './AdminApp';
import { initials, shortDate, type AdminClub } from './model';

export function AdminClubMark({ club }: { club: Pick<AdminClub, 'id' | 'name' | 'logo'> }) {
  const [failed, setFailed] = useState(false);
  return (
    <span className="club-mark" aria-hidden="true">
      {club.logo && !failed ? (
        <img
          src={`/api/admin/clubs/${encodeURIComponent(club.id)}/logo`}
          alt=""
          onError={() => setFailed(true)}
        />
      ) : (
        <span>{initials(club.name)}</span>
      )}
    </span>
  );
}

export default function AdminClubs() {
  const { api } = useAdmin();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') === 'archived' ? 'archived' : 'active';
  const [query, setQuery] = useState('');
  const clubs = useResource(() => api.adminClubs(status), [api, status]);
  const words = query.trim().toLowerCase();
  const shown = (clubs.value ?? []).filter(
    (c) =>
      !words ||
      c.name.toLowerCase().includes(words) ||
      c.id.includes(words) ||
      c.president?.email.toLowerCase().includes(words),
  );
  return (
    <>
      <PageHeading title="Clubs" description="Active clubs, and past clubs you archived." />
      <div className="admin-toolbar">
        <FilterTabs
          label="Club status"
          value={status}
          onChange={(next) => setParams(next === 'archived' ? { status: 'archived' } : {})}
          options={[
            { value: 'active', label: 'Active' },
            { value: 'archived', label: 'Past' },
          ]}
        />
        <label className="admin-search">
          <Search size={16} aria-hidden="true" />
          <input
            aria-label="Search clubs"
            placeholder="Search by club or president"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      </div>
      <Resource loading={clubs.loading} error={clubs.error} retry={clubs.reload}>
        {shown.length ? (
          <section className="panel">
            {shown.map((club) => (
              <Link
                key={club.id}
                to={`/admin/clubs/${encodeURIComponent(club.id)}`}
                className="document-row admin-club-row"
              >
                <AdminClubMark club={club} />
                <div>
                  <strong>{club.name}</strong>
                  <small>
                    {club.president ? `President: ${club.president.name}` : 'No president'} ·{' '}
                    {club.cabinet_size} {club.cabinet_size === 1 ? 'account' : 'accounts'}
                    {club.status === 'archived'
                      ? ` · archived ${shortDate(club.archived_at)}`
                      : ` · since ${shortDate(club.created_at)}`}
                  </small>
                </div>
              </Link>
            ))}
          </section>
        ) : (
          <EmptyState
            title={
              words ? 'No club matches' : status === 'active' ? 'No active clubs' : 'No past clubs'
            }
            description={
              status === 'archived' && !words
                ? 'Clubs you archive appear here and can be restored.'
                : undefined
            }
          />
        )}
      </Resource>
    </>
  );
}
