import { useEffect, useRef, useState } from 'react';
import { ImagePlus, Upload, Trash2 } from 'lucide-react';
import { useApp } from '../AppContext';
import { ClubMark } from './ClubMark';
import { ErrorNotice, Modal } from './ui';

export default function ClubIdentity() {
  const { api, me, isPresident, refresh, notify } = useApp();
  const input = useRef<HTMLInputElement>(null);
  const lock = useRef(false);
  const [file, setFile] = useState<File>();
  const [preview, setPreview] = useState<string>();
  const [error, setError] = useState<string>();
  const [pending, setPending] = useState(false);
  const [removing, setRemoving] = useState(false);
  useEffect(() => {
    if (!file) {
      setPreview(undefined);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  const clear = () => {
    setFile(undefined);
    if (input.current) input.current.value = '';
  };
  const editable = isPresident && api.mode === 'http';
  const change = async (remove = false) => {
    if (lock.current || (!remove && !file)) return;
    lock.current = true;
    setPending(true);
    setError(undefined);
    try {
      if (remove) await api.removeClubLogo(me.club.id);
      else await api.saveClubLogo(file!, me.club.id);
      clear();
      setRemoving(false);
      refresh();
      notify(remove ? 'Club logo removed.' : 'Club logo saved for your club.');
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'The logo could not be saved. Please try again.',
      );
    } finally {
      lock.current = false;
      setPending(false);
    }
  };
  return (
    <section className="panel club-identity" id="identity" aria-labelledby="club-identity-heading">
      <div className="panel-header">
        <div>
          <h2 id="club-identity-heading">Club identity</h2>
          <p>A familiar face for your club’s workspace and printed role references.</p>
        </div>
      </div>
      <div className="club-identity-content">
        <div
          className="club-identity-preview"
          role="img"
          aria-label={file ? 'Unsaved logo preview' : 'Current club logo'}
        >
          {preview ? (
            <img
              src={preview}
              alt="Selected club logo"
              onError={() => {
                setError('This image could not be opened. Choose a valid PNG, JPEG or WebP.');
                clear();
              }}
            />
          ) : (
            <ClubMark club={me.club} large />
          )}
        </div>
        <div className="club-identity-details">
          <h3>{me.club.name}</h3>
          <p>
            {file
              ? 'Preview · save to share this logo with your club.'
              : me.club.logo
                ? 'Your club’s saved logo.'
                : 'Add your club’s logo, or keep the initials.'}
          </p>
          {editable ? (
            <>
              <p className="inline-note" id="logo-help">
                PNG, JPEG or WebP · under 2 MB · up to 4096 px per side and 8 megapixels. A
                transparent PNG works well. Your logo keeps its original proportions.
              </p>
              <input
                ref={input}
                type="file"
                hidden
                aria-label="Choose club logo"
                accept="image/png,image/jpeg,image/webp"
                aria-describedby="logo-help"
                disabled={pending}
                onChange={(e) => {
                  const selected = e.target.files?.[0];
                  if (!selected) return;
                  setError(undefined);
                  if (
                    !['image/png', 'image/jpeg', 'image/webp'].includes(selected.type) ||
                    selected.size > 2 * 1024 * 1024 ||
                    selected.size === 0
                  ) {
                    setError('Choose a PNG, JPEG or WebP image under 2 MB.');
                    e.target.value = '';
                    return;
                  }
                  setFile(selected);
                }}
              />
              <div className="compact-actions">
                {file ? (
                  <>
                    <button
                      className="button primary"
                      disabled={pending || !preview}
                      onClick={() => change()}
                    >
                      <Upload size={14} />
                      {pending ? 'Saving logo…' : 'Save logo'}
                    </button>
                    <button className="button" disabled={pending} onClick={clear}>
                      Cancel
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      className="button"
                      disabled={pending}
                      onClick={() => input.current?.click()}
                    >
                      <ImagePlus size={14} />
                      {me.club.logo ? 'Replace logo' : 'Upload logo'}
                    </button>
                    {me.club.logo && (
                      <button
                        className="button subtle"
                        disabled={pending}
                        onClick={() => {
                          setError(undefined);
                          setRemoving(true);
                        }}
                      >
                        <Trash2 size={14} />
                        Remove logo
                      </button>
                    )}
                  </>
                )}
              </div>
            </>
          ) : (
            <p className="inline-note">
              {api.mode === 'demo'
                ? 'Sign in to your club to save a shared logo.'
                : 'Your president can update the club logo.'}
            </p>
          )}
          {!removing && <ErrorNotice message={error} />}
        </div>
      </div>
      <Modal
        open={removing}
        title="Remove the club logo?"
        onClose={() => {
          if (!pending) setRemoving(false);
        }}
      >
        <p>
          Your club’s initials will appear in its place. You can upload a logo again at any time.
        </p>
        <div className="form-actions">
          <button className="button danger" disabled={pending} onClick={() => change(true)}>
            {pending ? 'Removing…' : 'Remove logo'}
          </button>
          <button className="button" disabled={pending} onClick={() => setRemoving(false)}>
            Keep logo
          </button>
        </div>
        <ErrorNotice message={error} />
      </Modal>
    </section>
  );
}
