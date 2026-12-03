import { roleLabels, type Member } from '../api/types';

export default function Roster({
  members,
}: {
  members: Pick<Member, 'name' | 'email' | 'role' | 'role_name'>[];
}) {
  return (
    <ul className="turnover-roster">
      {members.map((member) => (
        <li key={member.email}>
          <div>
            <strong>{member.name}</strong>
            <span>{member.email}</span>
          </div>
          <span>{member.role_name ?? roleLabels[member.role]}</span>
        </li>
      ))}
    </ul>
  );
}
