import { useState } from 'react';
import { KeyRound } from 'lucide-react';
import { useApp } from '../AppContext';
import { useAction, useResource } from '../hooks';
import type { ModelKeyStatus } from '../api/model-key';
import { ErrorNotice, Resource } from './ui';

/** C-75: a president pastes their own OpenRouter key; every AI step then uses it until it is removed. */
export default function ModelKeyPanel() {
  const { api } = useApp();
  return api.mode === 'http' ? <KeyPanel /> : null;
}

function day(iso: string | null) {
  if (!iso) return '';
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
}

function credit(status: ModelKeyStatus) {
  const used = status.credit?.usage;
  const limit = status.credit?.limit;
  if (used == null) return '';
  return limit == null
    ? ` OpenRouter reports $${used.toFixed(2)} used so far.`
    : ` OpenRouter reports $${used.toFixed(2)} used of its $${limit.toFixed(2)} limit.`;
}

function KeyPanel() {
  const { api, isPresident } = useApp();
  const status = useResource(() => api.modelKey(), [api]);
  const action = useAction();
  const [key, setKey] = useState('');
  const [receipt, setReceipt] = useState('');
  const current = status.value;

  async function save() {
    setReceipt('');
    const result = await action.run(() => api.saveModelKey(key.trim()));
    if (result.ok) {
      setKey('');
      setReceipt(`Key checked with OpenRouter and saved.${credit(result.value)}`);
    }
    status.reload();
  }
  async function remove() {
    setReceipt('');
    const result = await action.run(() => api.removeModelKey());
    if (result.ok) setReceipt('Your key is no longer used.');
    status.reload();
  }

  return (
    <section className="panel" id="ai-key" aria-label="AI provider key">
      <div className="panel-header">
        <div>
          <h2>AI provider key</h2>
          <p>
            Every AI step in ClubOps (planning, chat, learning, drafts) runs on an OpenRouter key.
            You can use your own.
          </p>
        </div>
        <KeyRound size={20} className="section-line-icon" />
      </div>
      <Resource loading={status.loading} error={status.error} retry={status.reload}>
        {current && (
          <p>
            <strong>Now using: </strong>
            {current.source === 'app'
              ? `your key ending in ${current.last4}${current.set_by ? `, saved by ${current.set_by}` : ''}${current.set_at ? ` on ${day(current.set_at)}` : ''}.`
              : current.source === 'host'
                ? 'the key set up on the server.'
                : 'no key. AI steps will not run until a key is saved.'}
          </p>
        )}
      </Resource>
      {isPresident ? (
        <>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (key.trim()) void save();
            }}
          >
            <label className="field wide">
              <span>OpenRouter key</span>
              <input
                type="password"
                autoComplete="off"
                spellCheck={false}
                placeholder="sk-or-v1-…"
                maxLength={300}
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            </label>
            <div className="form-actions">
              <button
                className="button primary"
                type="submit"
                disabled={action.pending || key.trim().length < 20}
              >
                {action.pending ? 'Checking…' : 'Save and check key'}
              </button>
              {current?.source === 'app' && (
                <button
                  className="button"
                  type="button"
                  disabled={action.pending}
                  onClick={() => void remove()}
                >
                  Stop using this key
                </button>
              )}
            </div>
          </form>
          <p className="inline-note">
            Create a key at openrouter.ai/keys and paste it here. ClubOps checks it with OpenRouter
            first, stores it encrypted and never shows it again. It replaces the server&apos;s key
            for every AI step, for every club on this server, until you press Stop using this key.
          </p>
        </>
      ) : (
        <p className="inline-note">Only the president can change the key.</p>
      )}
      {receipt && <p role="status">{receipt}</p>}
      <ErrorNotice message={action.error} />
    </section>
  );
}
