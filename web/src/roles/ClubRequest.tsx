import { useState } from 'react';
import { createApi } from '../api';
import { GoogleSignIn } from '../components/GoogleSignIn';
import { Modal } from '../components/ui';

export default function ClubRequest({
  clientId,
  onOpenChange,
}: {
  clientId: string;
  onOpenChange: (open: boolean) => void;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [club, setClub] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [sent, setSent] = useState(false);
  return (
    <>
      <button
        className="text-button"
        onClick={() => {
          setOpen(true);
          onOpenChange(true);
        }}
      >
        Request access for a new club
      </button>
      <Modal
        open={open}
        title="New club access"
        onClose={() => {
          setOpen(false);
          onOpenChange(false);
        }}
      >
        {sent ? (
          <div role="status">
            <h3>Request received</h3>
            <p>
              The ClubOps admin will review your club request and e-mail you the decision. Sign in
              after approval.
            </p>
          </div>
        ) : (
          <>
            <label className="field">
              <span>Your name</span>
              <input
                required
                maxLength={120}
                value={name}
                disabled={confirmed}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label className="field">
              <span>Club name</span>
              <input
                required
                maxLength={120}
                value={club}
                disabled={confirmed}
                onChange={(event) => setClub(event.target.value)}
              />
            </label>
            {open && confirmed ? (
              <>
                <p>Confirm your Google account to send this request.</p>
                <GoogleSignIn
                  clientId={clientId}
                  pendingLabel="Sending your club request…"
                  onCredential={(credential) =>
                    createApi().requestClub({
                      name: name.trim(),
                      club_name: club.trim(),
                      credential,
                    })
                  }
                  onSuccess={() => setSent(true)}
                />
                <button className="text-button" onClick={() => setConfirmed(false)}>
                  Edit details
                </button>
              </>
            ) : (
              <button
                className="button primary"
                disabled={!name.trim() || !club.trim()}
                onClick={() => setConfirmed(true)}
              >
                Continue with Google
              </button>
            )}
          </>
        )}
      </Modal>
    </>
  );
}
