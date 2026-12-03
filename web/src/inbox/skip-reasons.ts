/** Plain wording for the Inbox's free-check skip codes. */

const notOsa = 'The original sender isn’t on the OSA staff list.';
const noForward = 'This doesn’t look like a forwarded email.';

const sentences = new Map<string, string>([
  // Codes the server sends.
  ['wrong_club_tag', 'It wasn’t sent to this club’s ClubOps address.'],
  ['unverified_sender', 'The address that forwarded it isn’t a verified cabinet address.'],
  ['missing_forward_headers', noForward],
  ['malformed_forward_headers', 'The forwarded sender and subject lines couldn’t be read.'],
  ['original_sender_not_osa', notOsa],
  ['empty_forward', 'The forwarded email has no text.'],
  ['already_read', 'This email has already been read once.'],
  // Shorter spellings used by the web fixtures.
  ['not_osa', notOsa],
  ['missing_headers', noForward],
]);

/** `code` is set only for a reason this build does not know, so it can be shown as a detail. */
export function describeSkip(reason: string): { sentence: string; code?: string } {
  const sentence = sentences.get(reason);
  return sentence ? { sentence } : { sentence: 'It didn’t pass the free checks.', code: reason };
}
