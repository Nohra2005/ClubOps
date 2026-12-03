import { useApp } from '../AppContext';
import { originalUrl } from '../api/client';
import type { KnowledgeItem } from '../api/types';
import { useAction } from '../hooks';
import { ErrorNotice } from './ui';

export default function DocumentActions({
  item,
  reload,
}: {
  item: KnowledgeItem;
  reload: () => void;
}) {
  const { api, hasFeature, isPresident, notify, refresh } = useApp();
  const action = useAction();
  const isImage = /^image\/(png|jpeg|webp)$/.test(item.mime_type || '');
  const readable = /\.(pdf|txt|md|csv|eml|xlsx)$/i.test(item.title);
  return (
    <>
      {item.sha256 && (
        <p className="inline-note">
          File version {item.sha256.slice(0, 12)} · {Math.ceil((item.size_bytes || 0) / 1024)} KB
        </p>
      )}
      {item.file_status === 'legacy' && (
        <p>The original was not retained. Upload it again to keep a copy.</p>
      )}
      {item.file_status === 'extracting' && (
        <p>Reading this file. Refresh to check its progress.</p>
      )}
      <div className="form-actions">
        {item.download_url && (
          <a className="button small" href={originalUrl(item.item_id)} download>
            Download original
          </a>
        )}
        {api.mode === 'http' && hasFeature('upload') && (
          <>
            {readable && ['saved', 'failed'].includes(item.file_status || '') && (
              <button
                className="button small"
                disabled={action.pending}
                onClick={async () => {
                  const result = await action.run(() => api.readDocument(item.item_id));
                  reload();
                  if (result.ok) notify('Reading complete. Check Review for proposed facts.');
                }}
              >
                {action.pending
                  ? 'Reading…'
                  : item.file_status === 'failed'
                    ? 'Retry reading'
                    : 'Read for facts'}
              </button>
            )}
            {isImage && item.download_url && isPresident && (
              <button
                className="button small"
                disabled={action.pending}
                onClick={async () => {
                  const result = await action.run(() => api.selectLogo(item.item_id));
                  if (result.ok) {
                    reload();
                    refresh(); // the header and Club identity show the new shared logo (C-56)
                    notify('Club logo saved for your club.');
                  }
                }}
              >
                Use as club logo
              </button>
            )}
          </>
        )}
      </div>
      <ErrorNotice message={action.error} />
    </>
  );
}
