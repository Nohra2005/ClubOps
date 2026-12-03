import { useState, type FormEvent } from 'react';
import { roleLabels, roles, type Role } from '../api/types';
import type { TurnoverInput, TurnoverOfficer } from './model';
const cabinetRoles = roles.filter((role) => role !== 'adviser');

/** A club role (J-25) an incoming officer can hold; HTTP mode only. */
export interface RoleChoice {
  key: string;
  name: string;
  role: Role;
}

export default function PrepareTerm({
  initial,
  pending,
  save,
  roleChoices,
}: {
  initial?: TurnoverInput;
  pending: boolean;
  save: (input: TurnoverInput) => void;
  roleChoices?: RoleChoice[];
}) {
  const blankOfficer = (key: string): TurnoverOfficer => {
    const choice = roleChoices?.find((role) => role.key === key);
    return choice
      ? { name: '', email: '', role: choice.role, role_key: choice.key }
      : { name: '', email: '', role: key as Role };
  };
  const nextRole = roleChoices
    ? (roleChoices.find((role) => role.key !== 'president')?.key ?? 'president')
    : 'events';
  const [input, setInput] = useState<TurnoverInput>(
    () =>
      initial ?? {
        label: '',
        start_date: '',
        end_date: '',
        officers: [blankOfficer('president')],
      },
  );
  const changeOfficer = (index: number, field: 'name' | 'email' | 'role', value: string) =>
    setInput({
      ...input,
      officers: input.officers.map((officer, i) => {
        if (i !== index) return officer;
        if (field !== 'role') return { ...officer, [field]: value };
        const choice = roleChoices?.find((role) => role.key === value);
        return choice
          ? { ...officer, role: choice.role, role_key: choice.key, role_name: choice.name }
          : { ...officer, role: value as Role };
      }),
    });
  function submit(event: FormEvent) {
    event.preventDefault();
    save(input);
  }
  return (
    <form className="panel turnover-form" onSubmit={submit}>
      <h2>Prepare the next term</h2>
      <div className="turnover-dates">
        <label className="field">
          <span>Term name</span>
          <input
            required
            maxLength={80}
            value={input.label}
            onChange={(event) => setInput({ ...input, label: event.target.value })}
            placeholder="e.g. Spring 2027"
          />
        </label>
        <label className="field">
          <span>Starts</span>
          <input
            required
            type="date"
            value={input.start_date}
            onChange={(event) => setInput({ ...input, start_date: event.target.value })}
          />
        </label>
        <label className="field">
          <span>Ends</span>
          <input
            required
            type="date"
            min={input.start_date}
            value={input.end_date}
            onChange={(event) => setInput({ ...input, end_date: event.target.value })}
          />
        </label>
      </div>
      <h3>Incoming officers</h3>
      {input.officers.map((officer, index) => (
        <fieldset className="turnover-officer" key={index} disabled={pending}>
          <legend>Officer {index + 1}</legend>
          <label className="field">
            <span>Name</span>
            <input
              required
              maxLength={120}
              value={officer.name}
              onChange={(event) => changeOfficer(index, 'name', event.target.value)}
            />
          </label>
          <label className="field">
            <span>Google email</span>
            <input
              required
              type="email"
              maxLength={254}
              value={officer.email}
              onChange={(event) => changeOfficer(index, 'email', event.target.value)}
            />
          </label>
          <label className="field">
            <span>Role</span>
            <select
              value={roleChoices ? (officer.role_key ?? '') : officer.role}
              onChange={(event) => changeOfficer(index, 'role', event.target.value)}
            >
              {roleChoices
                ? roleChoices.map((role) => (
                    <option key={role.key} value={role.key}>
                      {role.name}
                    </option>
                  ))
                : cabinetRoles.map((role) => (
                    <option key={role} value={role}>
                      {roleLabels[role]}
                    </option>
                  ))}
            </select>
          </label>
          {input.officers.length > 1 && (
            <button
              type="button"
              className="text-button"
              onClick={() =>
                setInput({ ...input, officers: input.officers.filter((_, i) => i !== index) })
              }
            >
              Remove officer {index + 1}
            </button>
          )}
        </fieldset>
      ))}
      <div className="form-actions">
        <button
          type="button"
          className="button"
          disabled={pending || input.officers.length >= 20}
          onClick={() =>
            setInput({ ...input, officers: [...input.officers, blankOfficer(nextRole)] })
          }
        >
          Add officer
        </button>
        <button className="button primary" disabled={pending}>
          Save and review
        </button>
      </div>
      <p className="inline-note">The current cabinet stays active until activation.</p>
    </form>
  );
}
