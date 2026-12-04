import { useEffect, useState } from 'react';
import { ExternalLink, Puzzle } from 'lucide-react';
import { useApp } from '../AppContext';
import { ErrorNotice } from '../components/ui';
import { useAction } from '../hooks';
import { extensionCommand, extensionId } from './bridge';

export function OsaFiller({ eventId }: { eventId: string }) {
  const { api, hasFeature } = useApp();
  const [installed, setInstalled] = useState(false);
  const [checked, setChecked] = useState(false);
  const action = useAction();
  const published =
    import.meta.env.VITE_OSA_EXTENSION_PUBLISHED === '1' && /^[a-p]{32}$/.test(extensionId);
  useEffect(() => {
    let active = true;
    void extensionCommand('PING').then(
      () => {
        if (active) {
          setInstalled(true);
          setChecked(true);
        }
      },
      () => {
        if (active) setChecked(true);
      },
    );
    return () => {
      active = false;
    };
  }, []);
  if (!hasFeature('plan_events')) return null;
  return (
    <section className="osa-filler" aria-label="Fill the OSA form">
      <div>
        <h3>
          <Puzzle size={17} aria-hidden="true" /> Fill the OSA form
        </h3>
        <p>
          Use the ClubOps desktop Chrome extension to fill this event’s latest saved answers. Sign
          in with AUB on the form, then click the extension to review and fill. You attach files and
          submit.
        </p>
        {api.mode === 'demo' && (
          <p className="inline-note">
            This workspace contains demo answers. Use them only for testing.
          </p>
        )}
      </div>
      <div className="compact-actions">
        {installed ? (
          <button
            className="button primary small"
            disabled={action.pending}
            onClick={async () => {
              await action.run(() => extensionCommand('OPEN_FORM', eventId));
            }}
          >
            <ExternalLink size={14} aria-hidden="true" /> Open OSA form for this event
          </button>
        ) : published ? (
          <a
            className="button primary small"
            href={`https://chromewebstore.google.com/detail/${extensionId}`}
            target="_blank"
            rel="noreferrer"
          >
            Install form filler
          </a>
        ) : (
          <p className="source-note">
            Store installation is not available yet. The preview below is for testing.
          </p>
        )}
        <button
          className="button small"
          disabled={action.pending}
          onClick={async () => {
            const response = await action.run(() => extensionCommand('PING'));
            setInstalled(response.ok);
            setChecked(true);
          }}
        >
          {installed ? 'Check connection' : 'Check installation'}
        </button>
      </div>
      <p className="source-note" role="status">
        {installed
          ? 'Extension connected.'
          : checked
            ? 'Extension not connected in this browser.'
            : 'Checking for the extension…'}
      </p>
      <ErrorNotice message={action.error} />
      {!published && (
        <details className="osa-preview-setup">
          <summary>Set up the extension preview for testing</summary>
          <ol>
            <li>
              <a href="/osa-extension-preview.zip" download>
                Download the extension preview
              </a>{' '}
              and extract the ZIP into a folder.
            </li>
            <li>
              Open <code>chrome://extensions</code>, enable Developer mode and choose Load unpacked.
              Select the extracted folder.
            </li>
            <li>Return here and choose Check installation. Keep ClubOps open when filling.</li>
          </ol>
          <p>
            Once the extension is published, installation will use Add to Chrome instead. Do not
            delete its folder while testing.
          </p>
        </details>
      )}
    </section>
  );
}
