/** Synthetic form controls based on the user's supplied question labels; no Microsoft/AUB data. */
import type { OsaSnapshot } from '../src/osa/protocol';

export const syntheticSnapshot: OsaSnapshot = {
  version: 1,
  scope: { clubId: 'synthetic-club', memberId: 'synthetic-member' },
  clubName: 'Synthetic Club',
  eventId: 'synthetic-event',
  title: 'Synthetic Workshop',
  revision: 2,
  demo: true,
  answers: [
    {
      fieldId: 'q01',
      label: 'Club / society name',
      value: 'Synthetic Club',
      origin: 'retrieved',
      file: false,
    },
    {
      fieldId: 'q09',
      label: 'Event title',
      value: 'Synthetic Workshop',
      origin: 'stated',
      file: false,
    },
    { fieldId: 'q10', label: 'Event type', value: 'Workshop', origin: 'stated', file: false },
    {
      fieldId: 'q12',
      label: 'Sustainable development goals',
      value: 'SDG 4: Quality Education',
      origin: 'inferred',
      file: false,
    },
    { fieldId: 'q13', label: 'Starting date', value: '2026-12-11', origin: 'stated', file: false },
    { fieldId: 'q15', label: 'Ending date', value: '2026-12-11', origin: 'stated', file: false },
    {
      fieldId: 'q18',
      label: 'Event description',
      value: 'Synthetic text\nwith a second line.',
      origin: 'stated',
      file: false,
    },
    { fieldId: 'q19', label: 'Materials needed', value: 'Yes', origin: 'stated', file: false },
    { fieldId: 'q20', label: 'Catering', value: 'No', origin: 'stated', file: false },
    {
      fieldId: 'q22',
      label: 'Audience',
      value: 'AUB and outside guests',
      origin: 'stated',
      file: false,
    },
    { fieldId: 'q25', label: 'Admission', value: 'Free entry', origin: 'stated', file: false },
    {
      fieldId: 'q27',
      label: 'Funding source',
      value: 'No expenses',
      origin: 'stated',
      file: false,
    },
    { fieldId: 'q34', label: 'Number of chairs', value: '12', origin: 'stated', file: false },
    { fieldId: 'q05', label: 'Student ID', value: '900000000', origin: 'stated', file: false },
    { fieldId: 'q08', label: 'Phone', value: '00000000', origin: 'stated', file: false },
    { fieldId: 'q29', label: 'Poster', value: '', origin: 'missing', file: true },
  ],
};

export function syntheticForm({
  customDates = false,
  duplicateSdg = false,
  customClub = false,
  clubOptions = ['Synthetic Club'],
} = {}) {
  const row = (n: number, label: string, control: string) =>
    `<section data-automation-id="questionItem"><h2 data-automation-id="questionTitle">${n}.${label}<span style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">${control.includes('type="checkbox"') ? 'Multiple choice.' : control.includes('type="radio"') ? 'Single choice.' : control.includes('textarea') ? 'Multi Line Text.' : 'Single line text.'}</span></h2>${control}</section>`;
  const choices = (n: number, values: string[], type = 'radio') =>
    values
      .map(
        (value) =>
          `<label><input type="${type}" name="q${n}" value="${value}" role="${type}" aria-checked="false">${value}</label>`,
      )
      .join('');
  return `<!doctype html><html lang="en"><meta charset="utf-8"><title>Synthetic OSA controls</title><style>body{font:16px system-ui;padding:20px}section{margin:20px}label{display:block}</style><form>
  ${row(1, 'Club/Society Name', customClub ? '<div role="combobox" aria-label="Club selection" tabindex="0">Select your answer</div>' : '<select aria-label="Club"><option value="">Select your answer</option><option>Synthetic Club</option></select>')}
  ${row(9, 'Event/Activity Title', '<textarea aria-label="Event title" maxlength="300"></textarea>')}
  ${row(10, 'Event/Activity Type', choices(10, ['Sport', 'Workshop'], 'checkbox'))}
  ${row(12, 'Which of the 17 SDGs does your event/activity contribute to?', choices(12, ['SDG 3: Good Health and Well-Being', 'SDG 4: Quality Education', ...(duplicateSdg ? ['SDG 4: Quality Education'] : [])], 'checkbox'))}
  ${row(13, 'Event Starting Date:', `<input aria-label="Start date" ${customDates ? 'type="text" role="combobox"' : 'type="date"'}>`)}
  ${row(15, 'Event Ending Date:', `<input aria-label="End date" ${customDates ? 'type="text" role="combobox"' : 'type="date"'}>`)}
  ${row(18, 'Please briefly describe your activity, including all pertinent details', '<textarea aria-label="Description"></textarea>')}
  ${row(19, 'Do you require any materials for your event (e.g., chairs, tables)?', choices(19, ['Yes', 'No']))}
  <div id="branch"></div>
  ${row(20, 'Does your event include catering?', choices(20, ['Yes', 'No']))}
  ${row(22, 'Please indicate if this event is open to AUB students only or AUB students and none-AUB students', choices(22, ['AUB students only', 'AUB students and Non-AUB students']))}
  ${row(25, 'Admission to the event is', choices(25, ['Free Entry', 'By ticket', 'Not applicable']))}
  ${row(27, 'How do you plan to cover the expenses of your event?', choices(27, ['Club Account', 'External Sponsor', 'No expenses']))}
  ${row(5, "Requester's AUB ID number", '<input aria-label="Student ID">')}
  ${row(8, 'Requester’s Phone', '<input aria-label="Phone">')}
  ${row(29, 'Promotional material', '<input aria-label="Poster" type="file">')}
  <button type="submit">Submit</button></form>
  <script>
  ${customClub ? `const club=document.querySelector('[aria-label="Club selection"]');club.setAttribute('aria-expanded','false');const closeClubs=()=>{document.getElementById('clubs')?.remove();club.setAttribute('aria-expanded','false')};club.addEventListener('keydown',e=>{if(e.key==='Escape')closeClubs()});club.onclick=function(){if(document.getElementById('clubs'))return closeClubs();const list=document.createElement('div');list.id='clubs';list.setAttribute('role','listbox');for(const name of ${JSON.stringify(clubOptions).replace(/"/g, "'")}){const option=document.createElement('button');option.type='button';option.setAttribute('role','option');option.textContent=name;option.onclick=()=>{club.textContent=name;closeClubs()};list.append(option)}club.setAttribute('aria-expanded','true');document.body.append(list)};` : ''}
  window.submits=0;document.querySelector('form').addEventListener('submit',e=>{e.preventDefault();window.submits++});
  document.querySelectorAll('input[type=radio],input[type=checkbox]').forEach(input=>input.addEventListener('change',()=>{document.querySelectorAll('[name="'+input.name+'"]').forEach(el=>el.setAttribute('aria-checked',String(el.checked)));if(input.name==='q19'){document.getElementById('branch').innerHTML=input.value==='Yes'?'${row(34, 'Number of chairs', '<input aria-label="Chairs" type="number">')}${row(35, 'Additional material instructions', '<input aria-label="Other materials">')}':''}}));
  ${customDates ? `document.querySelectorAll('input[role=combobox]').forEach(input=>{input.addEventListener('focus',()=>{document.getElementById('picker')?.remove();const picker=document.createElement('div');picker.id='picker';picker.setAttribute('role','grid');picker.innerHTML='<button type="button" role="gridcell" aria-label="December 11, 2026">11</button>';picker.querySelector('button').onclick=()=>{input.value='12/11/2026';picker.remove()};input.after(picker)});input.addEventListener('input',()=>{input.value=''})});` : ''}
  </script></html>`;
}
