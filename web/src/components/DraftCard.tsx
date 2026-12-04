import { useEffect, useState, type ReactNode } from 'react';
import { Copy, Mail, PenLine, RefreshCw } from 'lucide-react';
import { useApp } from '../AppContext';
import { draftLabels, toneLabels, type Draft, type DraftTone, type DraftType } from '../api/types';
import { useAction } from '../hooks';
import { copyText } from '../lib';
import { ErrorNotice, Modal } from './ui';
import { AiActivity } from './AiActivity';
import { LimitedTextarea } from './LimitedTextarea';
import './draft-card.css';

type BodyProps = {
  type: DraftType;
  draft?: Draft;
  canEdit: boolean;
  onGenerate: (instruction: string | undefined, tone: DraftTone) => Promise<unknown>;
  onSave: (text: string) => Promise<unknown>;
};

/* The card and its heading stay mounted when a switcher changes the type, so the switch keeps
   keyboard focus; the body is keyed by type, so one draft's edits never move to another. */
export function DraftCard({ switcher, ...body }: BodyProps & { switcher?: ReactNode }) {
  return (
    <section className="draft-card">
      <div className="draft-heading">
        <span className="draft-type-icon">
          <PenLine size={17} />
        </span>
        <div className="draft-title">
          <h3>{draftLabels[body.type]}</h3>
          <span className="draft-label">{body.draft ? 'Draft · not sent' : 'Not written yet'}</span>
        </div>
        {switcher}
      </div>
      <DraftBody key={body.type} {...body} />
    </section>
  );
}

function DraftBody({ type, draft, canEdit, onGenerate, onSave }: BodyProps) {
  const { notify } = useApp();
  const action = useAction();
  const [text, setText] = useState(draft?.text ?? '');
  const [rewrite, setRewrite] = useState(false);
  const [instruction, setInstruction] = useState('');
  const [writing, setWriting] = useState(false);
  // A rewrite keeps the tone the draft was written in unless the person picks another (D-336).
  const [tone, setTone] = useState<DraftTone>(draft?.tone ?? 'usual');
  useEffect(() => {
    setText(draft?.text ?? '');
  }, [draft?.text]);
  useEffect(() => {
    setTone(draft?.tone ?? 'usual');
  }, [draft?.tone]);
  const closeRewrite = () => {
    setRewrite(false);
    setTone(draft?.tone ?? 'usual');
  };
  const toneChanged = tone !== (draft?.tone ?? 'usual');
  const tonePicker = (
    <label className="field">
      <span>Tone</span>
      <select
        aria-label={`${draftLabels[type]} tone`}
        value={tone}
        onChange={(e) => setTone(e.target.value as DraftTone)}
        disabled={action.pending}
      >
        {(Object.keys(toneLabels) as DraftTone[]).map((value) => (
          <option key={value} value={value}>
            {toneLabels[value]}
          </option>
        ))}
      </select>
    </label>
  );
  const generate = async (instruction?: string) => {
    setWriting(true);
    const result = await action.run(() => onGenerate(instruction, tone));
    setWriting(false);
    if (result.ok) {
      setRewrite(false);
      setInstruction('');
    }
  };
  return (
    <>
      {draft ? (
        <>
          <textarea
            aria-label={`${draftLabels[type]} draft`}
            value={text}
            readOnly={!canEdit}
            onChange={(e) => setText(e.target.value)}
            rows={7}
          />
          <div className="draft-actions">
            <button
              className="button small"
              onClick={async () => {
                const result = await action.run(() => copyText(text));
                if (result.ok) notify('Draft copied. Review it before sharing.');
              }}
              disabled={action.pending}
            >
              <Copy size={13} /> Copy
            </button>
            {type === 'sponsor_email' && (
              <a
                className="button small"
                href={`mailto:${encodeURIComponent(draft.recipient ?? '')}?subject=${encodeURIComponent(draft.subject ?? '')}&body=${encodeURIComponent(text)}`}
              >
                <Mail size={13} /> Open in email
              </a>
            )}
            {canEdit && (
              <>
                <button
                  className="button small"
                  onClick={() => setRewrite(true)}
                  disabled={action.pending}
                >
                  <RefreshCw size={12} /> Rewrite
                </button>
                {text !== draft.text && (
                  <button
                    className="button small primary"
                    disabled={action.pending}
                    onClick={async () => {
                      const result = await action.run(() => onSave(text));
                      if (result.ok) notify('Draft edits saved. Nothing was sent.');
                    }}
                  >
                    Save edits
                  </button>
                )}
              </>
            )}
          </div>
        </>
      ) : (
        <div className="draft-empty">
          {writing && !rewrite ? (
            <div className="draft-writing">
              <div className="draft-skeleton" aria-hidden="true">
                <i />
                <i />
                <i />
              </div>
              <AiActivity label="Writing your draft…" />
            </div>
          ) : (
            <p className="draft-placeholder">
              {canEdit ? 'The draft will appear here.' : 'No draft yet.'}
            </p>
          )}
          {canEdit && (
            <div className="draft-controls">
              {tonePicker}
              <button className="button small" disabled={action.pending} onClick={() => generate()}>
                <PenLine size={13} />
                {action.pending ? 'Writing…' : 'Write draft'}
              </button>
            </div>
          )}
        </div>
      )}
      {draft && writing && !rewrite && <AiActivity label="Writing your draft…" />}
      <ErrorNotice message={action.error} />
      <Modal
        open={rewrite}
        title={`Rewrite ${draftLabels[type].toLowerCase()}`}
        onClose={closeRewrite}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (instruction.trim() || toneChanged) generate(instruction.trim() || undefined);
          }}
        >
          {rewrite && tonePicker}
          <label className="field">
            <span>What should change?</span>
            <LimitedTextarea
              autoFocus
              rows={4}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              required={!toneChanged}
              maxLength={1000}
              placeholder="Make it shorter, or add a detail…"
            />
          </label>
          <p className="inline-note">
            This uses AI when you click Rewrite. Your current draft stays until a new one is ready.
            The tone changes the wording only: names, numbers and links stay as they are.
          </p>
          <div className="form-actions">
            <button
              className="button primary"
              disabled={action.pending || (!instruction.trim() && !toneChanged)}
            >
              {action.pending ? 'Rewriting…' : 'Rewrite'}
            </button>
            <button type="button" className="button" onClick={closeRewrite}>
              Cancel
            </button>
          </div>
          <ErrorNotice message={action.error} />
          {writing && <AiActivity label="Rewriting your draft…" />}
        </form>
      </Modal>
    </>
  );
}
