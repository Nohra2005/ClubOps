import type { Ref, TextareaHTMLAttributes } from 'react';

type Props = TextareaHTMLAttributes<HTMLTextAreaElement> & {
  value: string;
  maxLength: number;
  ref?: Ref<HTMLTextAreaElement>;
};

/** A textarea that says how close it is to its limit (F-634). The browser cuts a longer paste without a word,
 * so from 90% of the limit the count shows, and at the limit it says the end was not kept. */
export function LimitedTextarea(props: Props) {
  const { value, maxLength } = props;
  return (
    <>
      <textarea {...props} />
      {value.length >= maxLength * 0.9 && (
        <small role="status">
          {value.length} / {maxLength} characters
          {value.length >= maxLength
            ? ': the limit. Anything past it was not kept; shorten it or add the rest later.'
            : '.'}
        </small>
      )}
    </>
  );
}
