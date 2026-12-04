import type { FillOptions, FillResult, OsaSnapshot } from '../src/osa/protocol';

/** Serialized by chrome.scripting: all runtime helpers must stay inside this function. */
export async function fillOsaForm(
  snapshot: OsaSnapshot,
  options: FillOptions,
): Promise<FillResult> {
  const formId = 'Glu6x7ZB6UOhIG_2VK2hN5jmnxmaqkRAgNSRr466FSJURTdOMzNSWEdEVlNMS01CVDdPMVlQU1hMUC4u';
  if (
    location.origin !== 'https://forms.cloud.microsoft' ||
    location.pathname !== '/Pages/ResponsePage.aspx' ||
    new URLSearchParams(location.search).getAll('id').length !== 1 ||
    new URLSearchParams(location.search).get('id') !== formId
  )
    throw new Error('Open the supported OSA proposal form and finish AUB sign-in first.');
  // One operation per form tab, even if two popup windows start at once.
  const root = document.documentElement;
  if (root.hasAttribute('data-clubops-filling'))
    throw new Error('This form is already being filled.');
  root.setAttribute('data-clubops-filling', 'true');
  try {
    const wait = () => new Promise<void>((resolve) => setTimeout(resolve, 180));
    const norm = (text: string | null | undefined) =>
      (text || '')
        .normalize('NFKC')
        .replace(/[‘’]/g, "'")
        .replace(/[^\p{L}\p{N}]+/gu, ' ')
        .trim()
        .toLowerCase();
    const visible = (element: Element) =>
      !!element.getClientRects().length &&
      getComputedStyle(element).visibility !== 'hidden' &&
      !element.closest('[hidden],[aria-hidden="true"]');
    // Microsoft Forms appends screen-reader-only text to each title with no space
    // ("Event/Activity TitleMulti Line Text."). Read only what a person sees.
    const srOnly = (element: Element) => {
      const box = element.getBoundingClientRect();
      const style = getComputedStyle(element);
      return (
        element.closest('[aria-hidden="true"]') !== null ||
        (style.position === 'absolute' && box.width <= 1 && box.height <= 1)
      );
    };
    const heading = (row: Element) => {
      const title = row.querySelector('[data-automation-id="questionTitle"]') || row;
      const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
      let text = '';
      for (let node = walker.nextNode(); node; node = walker.nextNode())
        if (!node.parentElement || !srOnly(node.parentElement)) text += ` ${node.textContent}`;
      return text.replace(
        /(single line text|multi ?line text|multiple choice|single choice|file upload)\.?\s*$/i,
        '',
      );
    };
    const stripNumber = (text: string) => text.replace(/^\s*\d+\s*[.)]\s*/, '');
    // Labels supplied by the user and the observed 2026-2027 OSA form, not invented rules.
    const aliases: Record<number, string> = {
      1: 'Club/Society Name',
      2: 'If your Club/Society is not listed',
      3: "Requester's First Name",
      4: "Requester's Last Name",
      5: "Requester's AUB ID number",
      6: "Requester's Position in the Club/Society",
      7: "Requester's AUB E-mail",
      8: "Requester's Phone",
      9: 'Event/Activity Title',
      10: 'Event/Activity Type',
      11: 'If you chose other, please specify',
      12: 'Which of the 17 SDGs does your event/activity contribute to',
      13: 'Event Starting Date',
      14: 'Event Starting Time',
      15: 'Event Ending Date',
      16: 'Event Ending Time',
      17: 'Event Location',
      18: 'Please briefly describe your activity',
      19: 'Do you require any materials for your event',
      20: 'Does your event include catering',
      22: 'Please indicate if this event is open to AUB students only',
      23: 'Please indicate the approximate number of guests',
      25: 'Admission to the event',
      26: 'If the event/activity requires admission by ticket',
      27: 'How do you plan to cover the expenses',
      28: 'For safety measures, in case your event includes a reception',
      32: "Adviser's Name",
      33: "Adviser's AUB Email",
    };
    const rows = () =>
      [...document.querySelectorAll('[data-automation-id="questionItem"],.office-form-question')]
        .filter(visible)
        .filter((row) => !row.querySelector('[data-automation-id="questionItem"]'));
    if (!rows().length) throw new Error('The form is not ready. Finish AUB sign-in, then retry.');
    const findRow = (answer: OsaSnapshot['answers'][number]) => {
      const number = Number(answer.fieldId.slice(1));
      const expected = [answer.label, aliases[number]].filter(Boolean).map(norm);
      const found = rows().filter((row) => {
        const label = norm(stripNumber(heading(row)));
        return expected.some(
          (candidate) =>
            label === candidate ||
            // Only the explicit form aliases may be prefixes (some headings include help text).
            (candidate === norm(aliases[number]) && label.startsWith(candidate + ' ')),
        );
      });
      return found.length === 1 ? found[0] : undefined;
    };
    const result: FillResult = {
      eventId: snapshot.eventId,
      title: snapshot.title,
      revision: snapshot.revision,
      rows: [],
    };
    const report = (
      answer: OsaSnapshot['answers'][number],
      state: 'filled' | 'kept' | 'manual',
      reason: string,
    ) => result.rows.push({ fieldId: answer.fieldId, label: answer.label, state, reason });
    const textControl = (row?: Element) =>
      row?.querySelector<HTMLInputElement | HTMLTextAreaElement>(
        'textarea,input:not([type]),input[type="text"],input[type="date"],input[type="time"],input[type="number"],input[type="email"],input[type="tel"]',
      );
    const nativeSet = (element: HTMLInputElement | HTMLTextAreaElement, value: string) => {
      element.focus();
      const proto =
        element.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value')!.set!.call(element, value);
      element.dispatchEvent(
        new InputEvent('input', { bubbles: true, inputType: 'insertText', data: value }),
      );
      element.dispatchEvent(new Event('change', { bubbles: true }));
      element.blur();
      element.dispatchEvent(new FocusEvent('focusout', { bubbles: true }));
    };
    const choiceInputs = (row: Element) => [
      ...row.querySelectorAll<HTMLInputElement>('input[type="radio"],input[type="checkbox"]'),
    ];
    const choiceLabel = (input: HTMLInputElement) =>
      input.value && input.value !== 'on'
        ? input.value
        : input.getAttribute('aria-label') ||
          input.closest('label')?.textContent ||
          input.parentElement?.textContent ||
          '';
    const parseDate = (value: string) => {
      const parts =
        value.match(/^(\d{4})-(\d{2})-(\d{2})(?:T.*)?$/) ||
        value.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
      if (!parts) return;
      const iso =
        parts[1].length === 4
          ? `${parts[1]}-${parts[2]}-${parts[3]}`
          : `${parts[3]}-${parts[1].padStart(2, '0')}-${parts[2].padStart(2, '0')}`;
      const [year, month, day] = iso.split('-').map(Number);
      const date = new Date(year, month - 1, day, 12);
      if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day)
        return;
      return { iso, local: `${month}/${day}/${year}`, year, month, day };
    };
    const apply = async (answer: OsaSnapshot['answers'][number]): Promise<boolean> => {
      const number = Number(answer.fieldId.slice(1));
      if (answer.file || [21, 24, 29, 30, 31].includes(number)) {
        report(answer, 'manual', 'Attach this file yourself on the OSA form.');
        return true;
      }
      if ([5, 8].includes(number)) {
        report(answer, 'manual', 'Enter this personal detail directly on the OSA form.');
        return true;
      }
      if (!answer.value.trim() || answer.origin === 'missing') {
        report(answer, 'manual', 'No complete saved answer; review this field.');
        return true;
      }
      if (['inferred', 'default'].includes(answer.origin) && !options.includeGuesses) {
        report(answer, 'manual', 'Suggested answer left for your review.');
        return true;
      }
      const row = findRow(answer);
      if (!row) return false; // Retry after branch-driving choices have settled.
      const inputs = choiceInputs(row);
      if (inputs.length) {
        const tokens = answer.value
          .split(/[;\n|]+/)
          .map(norm)
          .filter(Boolean);
        // Audience wording differs between the saved view model and the live form.
        if (number === 22 && norm(answer.value) === 'aub and outside guests')
          tokens.splice(0, tokens.length, norm('AUB students and Non-AUB students'));
        const desired: HTMLInputElement[] = [];
        for (const token of tokens) {
          const matches = inputs.filter((input) => norm(choiceLabel(input)) === token);
          if (matches.length !== 1) {
            report(answer, 'manual', 'An option is missing or ambiguous. Choose it on the form.');
            return true;
          }
          desired.push(matches[0]);
        }
        if (inputs.some((input) => input.type === 'radio') && desired.length !== 1) {
          report(answer, 'manual', 'The form requires exactly one choice.');
          return true;
        }
        if (inputs.some((input) => input.disabled && input.checked !== desired.includes(input))) {
          report(answer, 'manual', 'This option is disabled.');
          return true;
        }
        const differs = inputs.some((input) => input.checked !== desired.includes(input));
        if (inputs.some((input) => input.checked) && differs && !options.overwrite) {
          report(answer, 'kept', 'Existing selection kept. Enable replacement to change it.');
          return true;
        }
        // Validate every target first. Then replace the entire checkbox set, not just add to it.
        for (const input of inputs) {
          if (input.type === 'checkbox' && input.checked && !desired.includes(input)) input.click();
        }
        for (const input of desired) if (!input.checked) input.click();
        await wait();
        const fresh = findRow(answer);
        const actual = fresh
          ? choiceInputs(fresh)
              .filter((input) => input.checked)
              .map((input) => norm(choiceLabel(input)))
              .sort()
          : [];
        const wanted = desired.map((input) => norm(choiceLabel(input))).sort();
        report(
          answer,
          JSON.stringify(actual) === JSON.stringify(wanted) ? 'filled' : 'manual',
          JSON.stringify(actual) === JSON.stringify(wanted)
            ? 'Selection verified.'
            : 'Selection did not persist; check it.',
        );
        return true;
      }
      const dropdown = row.querySelector<HTMLSelectElement | HTMLElement>(
        'select,[role="combobox"]:not(input),[aria-haspopup="listbox"]:not(input)',
      );
      if (dropdown) {
        if (dropdown instanceof HTMLSelectElement) {
          const matches = [...dropdown.options].filter(
            (option) => norm(option.textContent) === norm(answer.value),
          );
          if (matches.length !== 1 || matches[0].disabled) {
            report(answer, 'manual', 'Choose the matching dropdown option yourself.');
            return true;
          }
          if (dropdown.value && dropdown.value !== matches[0].value && !options.overwrite) {
            report(answer, 'kept', 'Existing dropdown answer kept.');
            return true;
          }
          dropdown.value = matches[0].value;
          dropdown.dispatchEvent(new Event('change', { bubbles: true }));
          await wait();
          const fresh = findRow(answer)?.querySelector('select');
          report(
            answer,
            fresh?.value === matches[0].value ? 'filled' : 'manual',
            fresh?.value === matches[0].value
              ? 'Dropdown selection verified.'
              : 'Dropdown selection did not persist.',
          );
        } else {
          const previous = norm(dropdown.textContent || dropdown.getAttribute('aria-label'));
          if (previous === norm(answer.value)) {
            report(answer, 'filled', 'Dropdown selection already matches.');
            return true;
          }
          if (
            previous &&
            !/select your answer|select an option|select answer/.test(previous) &&
            !options.overwrite
          ) {
            report(answer, 'kept', 'Existing dropdown answer kept.');
            return true;
          }
          dropdown.click();
          await wait();
          const candidates = [
            ...document.querySelectorAll<HTMLElement>(
              '[role="option"],[data-automation-id="choiceItem"]',
            ),
          ].filter(visible);
          const wanted = norm(answer.value);
          let matches = candidates.filter((option) => norm(option.textContent) === wanted);
          // The OSA list may word a club slightly differently ("AUB Running Club"); accept one
          // unique option that contains the saved name, never a guess between several.
          if (!matches.length && wanted.length >= 4)
            matches = candidates.filter((option) => {
              const text = norm(option.textContent);
              return text.length >= 4 && (text.includes(wanted) || wanted.includes(text));
            });
          if (matches.length !== 1) {
            for (const target of [document.activeElement, dropdown])
              target?.dispatchEvent(
                new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }),
              );
            await wait();
            if (dropdown.getAttribute('aria-expanded') === 'true') {
              dropdown.click();
              await wait();
            }
            report(
              answer,
              'manual',
              matches.length
                ? 'Several dropdown options match; choose yours.'
                : 'Your club is not in this dropdown list; choose it yourself.',
            );
            return true;
          }
          const chosen = norm(matches[0].textContent);
          matches[0].click();
          await wait();
          const fresh = findRow(answer)?.querySelector(
            '[role="combobox"],[aria-haspopup="listbox"]',
          );
          const accepted =
            fresh && norm(fresh.textContent || fresh.getAttribute('aria-label')) === chosen;
          report(
            answer,
            accepted ? 'filled' : 'manual',
            accepted
              ? 'Dropdown selection verified.'
              : 'Dropdown clicked; verify the selected club.',
          );
        }
        return true;
      }
      const element = textControl(row);
      if (!element || element.disabled || element.readOnly) {
        report(answer, 'manual', 'No supported editable control found.');
        return true;
      }
      if (element.value.trim() && !options.overwrite) {
        report(answer, 'kept', 'Existing text kept.');
        return true;
      }
      if (element.maxLength >= 0 && answer.value.length > element.maxLength) {
        report(answer, 'manual', 'Saved answer exceeds this field’s length limit.');
        return true;
      }
      if ([13, 15].includes(number) || element.type === 'date') {
        const date = parseDate(answer.value);
        if (!date) {
          report(answer, 'manual', 'Saved date format is unsupported.');
          return true;
        }
        element.focus();
        element.click();
        await wait();
        const day = [
          ...document.querySelectorAll<HTMLElement>(
            'button:not([type="submit"]),[role="gridcell"],[role="option"]',
          ),
        ]
          .filter(visible)
          .find(
            (node) =>
              !node.matches('[disabled],[aria-disabled="true"]') &&
              [
                node.getAttribute('aria-label'),
                node.getAttribute('title'),
                node.getAttribute('data-date'),
              ].some((value) => {
                if (!value || !/\d{4}/.test(value)) return false;
                const candidate = new Date(value);
                return (
                  candidate.getFullYear() === date.year &&
                  candidate.getMonth() + 1 === date.month &&
                  candidate.getDate() === date.day
                );
              }),
          );
        if (day) {
          day.click();
          await wait();
        }
        if (parseDate(textControl(findRow(answer))?.value || '')?.iso !== date.iso) {
          nativeSet(
            textControl(findRow(answer)) || element,
            element.type === 'date' ? date.iso : date.local,
          );
          await wait();
        }
        const accepted = parseDate(textControl(findRow(answer))?.value || '')?.iso === date.iso;
        report(
          answer,
          accepted ? 'filled' : 'manual',
          accepted ? 'Date verified.' : 'Date was not accepted; choose it in the date picker.',
        );
        return true;
      }
      nativeSet(element, answer.value);
      await wait();
      let fresh = textControl(findRow(answer));
      if (fresh && fresh.value !== answer.value) {
        nativeSet(fresh, answer.value);
        await wait();
        fresh = textControl(findRow(answer));
      }
      const accepted = fresh?.value === answer.value && fresh.validity.valid;
      report(
        answer,
        accepted ? 'filled' : 'manual',
        accepted
          ? 'Saved answer verified.'
          : 'The form rejected or changed this answer; review it.',
      );
      return true;
    };
    const controllers = new Set(['q01', 'q10', 'q19', 'q20', 'q22', 'q25', 'q27']);
    const ordered = [...snapshot.answers].sort(
      (a, b) => Number(controllers.has(b.fieldId)) - Number(controllers.has(a.fieldId)),
    );
    let pending: OsaSnapshot['answers'] = [];
    for (const answer of ordered) {
      try {
        if (!(await apply(answer))) pending.push(answer);
      } catch {
        report(answer, 'manual', 'Could not fill this control. Review it on the form.');
      }
    }
    await wait();
    for (const answer of pending) {
      try {
        if (!(await apply(answer)))
          report(
            answer,
            'manual',
            'Not on the form yet: it appears after an earlier answer. Answer that, then Fill again (your answers stay).',
          );
      } catch {
        report(answer, 'manual', 'Could not fill this control.');
      }
    }
    pending = [];
    // Branches can reveal controls for which ClubOps has no saved answer. Never fabricate one.
    const known = new Set(snapshot.answers.map((answer) => findRow(answer)).filter(Boolean));
    for (const row of rows()) {
      if (!known.has(row) && row.querySelector('input,textarea,select,[role="combobox"]'))
        result.rows.push({
          fieldId: 'manual',
          label: stripNumber(heading(row)).slice(0, 300),
          state: 'manual',
          reason: 'Additional form question; complete it yourself.',
        });
    }
    return result;
  } finally {
    root.removeAttribute('data-clubops-filling');
  }
}
