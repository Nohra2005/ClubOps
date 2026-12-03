import { useState } from 'react';
import type { Club } from '../api/types';

/** Decorative next to a visible club name. Never crop or redraw an officer's logo. */
export function ClubMark({ club, large = false }: { club: Club; large?: boolean }) {
  const [failed, setFailed] = useState<string>();
  const url = club.logo?.url;
  return (
    <span className={`club-mark${large ? ' club-mark--large' : ''}`} aria-hidden="true">
      {url && failed !== url ? (
        <img key={`${club.id}:${url}`} src={url} alt="" onError={() => setFailed(url)} />
      ) : (
        <span>{club.initials}</span>
      )}
    </span>
  );
}
