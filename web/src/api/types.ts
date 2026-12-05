import type { TurnoverState } from '../turnover/model';
import type { HandoverInterview } from '../handover/interview';
import type { ClubLogo } from './branding';

/** Frontend view models from the UI spec. These do not change the Python contracts. */
export type Role =
  | 'president'
  | 'vice_president'
  | 'secretary'
  | 'treasurer'
  | 'events'
  | 'sponsorship'
  | 'communications'
  | 'adviser';
export const roles: Role[] = [
  'president',
  'vice_president',
  'secretary',
  'treasurer',
  'events',
  'sponsorship',
  'communications',
  'adviser',
];
export const roleLabels: Record<Role, string> = {
  president: 'President',
  vice_president: 'Vice president',
  secretary: 'Secretary',
  treasurer: 'Treasurer',
  events: 'Events',
  sponsorship: 'Sponsorship',
  communications: 'Social Media',
  adviser: 'Adviser',
};
export type Origin = 'stated' | 'retrieved' | 'computed' | 'inferred' | 'default' | 'missing';
export type EventStatus = 'draft' | 'planned' | 'approved' | 'done' | 'closed' | 'cancelled';
export type TaskState = 'todo' | 'due_today' | 'overdue' | 'done';
export type KnowledgeTab = 'rules' | 'tips' | 'documents' | 'contacts';
/** Where a contact sits on the Contacts tab (F-605). */
export type ContactSection = 'aub' | 'sponsors' | 'organisations' | 'vendors' | 'other';
export type DraftType =
  | 'announcement'
  | 'reminder'
  | 'sponsor_email'
  | 'instagram'
  | 'poster'
  | 'expense'
  | 'impact_report';
export const draftLabels: Record<DraftType, string> = {
  announcement: 'WhatsApp announcement',
  reminder: 'Reminder message',
  sponsor_email: 'Sponsor email',
  instagram: 'Instagram caption',
  poster: 'Poster text',
  expense: 'Expense form',
  impact_report: 'Impact report',
};
export interface Club {
  logo?: ClubLogo | null;
  id: string;
  name: string;
  initials: string;
  setup_complete: boolean;
}
export interface Member {
  role_key?: string;
  role_name?: string;
  member_id: string;
  name: string;
  email: string;
  role: Role;
}
export const clubFeatures = [
  'plan_events',
  'approve_plans',
  'tasks',
  'drafts',
  'chat',
  'upload',
  'review_approve',
  'knowledge_edit',
  'inbox',
  'calendar_access',
] as const;
export type ClubFeature = (typeof clubFeatures)[number];

export interface Me {
  role_key?: string;
  role_name?: string;
  features?: ClubFeature[];
  user: Member;
  role: Role;
  club: Club;
  counts: { overdue_events: number; review: number; reminders: number };
  demo?: boolean;
  /** HTTP: successors who accepted and wait for the outgoing officer to press Leave (only this viewer's). */
  handover_accepted?: import('../handover/invites').HandoverInvite[];
  demo_term?: {
    id: string;
    label: string;
    start_date: string;
    end_date: string;
    acknowledged: boolean;
  };
  /** HTTP (C-39): the club's active term; `officer` is true when this session's member is one of its officers. */
  term?: {
    id: string;
    label: string;
    start_date: string;
    end_date: string;
    officer: boolean;
    acknowledged: boolean;
  } | null;
}
export interface Source {
  original_id?: string;
  item_id: string;
  label: string;
  quote?: string;
  kind?: 'document' | 'email' | 'note' | 'debrief' | 'interview';
  authority?: 'official_document' | 'office_email' | 'stated_by_president';
}
export interface Provenance {
  origin: Origin;
  source?: Source;
}
export interface EventFields {
  title: string;
  date: string;
  time: string;
  end_time: string;
  venue: string;
  audience: string;
  organizer: string;
  expected_attendance: string;
  budget: string;
  sponsors: string;
  has_prizes: string;
  catering: string;
  partner_clubs: string;
  description: string;
}
/** The details still Missing or "Not confirmed yet": Approve needs every one, as the server checks (F-645). */
export const unfilledFields = (fields: EventFields) =>
  (Object.keys(fields) as (keyof EventFields)[]).filter((key) => !fields[key]?.trim());
export interface EventSummary {
  event_id: string;
  title: string;
  start: string;
  end: string;
  venue: string;
  status: EventStatus;
  task_count: number;
  tasks_done: number;
  overdue_tasks: number;
  event_type: string;
  plan_outdated: boolean;
}
export interface Warning {
  warning_id: string;
  name: string;
  why: string;
  uncertain: boolean;
  question?: string;
  ask?: string;
  source: Source;
}
export interface Task {
  task_id: string;
  event_id?: string;
  title: string;
  due: string;
  owner_role: Role;
  state: TaskState;
  requirement_id?: string;
  source?: Source;
  /** The draft on the Drafts tab that does this task (written only on a click). */
  draft_type?: DraftType;
  /** The approved club habit this task comes from. */
  from_item?: string;
  /** A task the cabinet marked not needed; listed for restoring (D-304, F-652). */
  not_needed?: boolean;
  /** Added by a member, not the planner; it stays when the plan is rebuilt (J-32). */
  manual?: boolean;
  /** An OSA approval past its date: ask OSA for an exception (F-599). */
  too_late?: boolean;
  /** A too-late task is due today; this is the OSA deadline it missed (F-617). */
  missed_deadline?: string;
}
/** A member's own task. `request_id` makes a repeated send the same task. */
export interface NewTask {
  request_id: string;
  revision: number;
  title: string;
  due: string;
  owner_role: Role;
}
/** A task past its due date and not done, for the home page (D-282). */
export interface LateTask {
  task_id: string;
  event_id: string;
  event: string;
  title: string;
  owner_role: Role;
  due: string;
  days_late: number;
  /** An OSA approval past its date: ask OSA for an exception (F-599). */
  too_late?: boolean;
}
export interface ProposalAnswer {
  field_id: string;
  label: string;
  value: string;
  origin: Origin;
  source?: Source;
  /** Why ClubOps left it empty or guessed it, and what the person does (F-632). */
  note?: string;
  /** False when the answer cannot be typed on the tab (student ID, phone, a file). Demo rows leave it out. */
  editable?: boolean;
  /** A file the person attaches on the OSA form; ClubOps cannot upload files. */
  file?: boolean;
}
/** How a draft sounds (D-336). Only the wording changes; names, numbers and links stay. */
export type DraftTone = 'usual' | 'casual' | 'formal';
export const toneLabels: Record<DraftTone, string> = {
  usual: 'Usual',
  casual: 'Casual, with emoji',
  formal: 'Formal',
};
export interface Draft {
  type: DraftType;
  text: string;
  tone?: DraftTone;
  recipient?: string;
  subject?: string;
  updated_at?: string;
  template_version?: string;
  based_on?: string[];
  state?: 'draft';
}
export interface Tip {
  item_id: string;
  title: string;
  statement: string;
  source: Source;
}
/** A rule the plan dropped, with why (F-546). `lifted`: a cabinet answer removed an every-event rule. */
export interface NotNeeded {
  item_id: string;
  title: string;
  why: string;
  quote: string;
  lifted: boolean;
  source: Source;
}
export interface Leader {
  id: string;
  name: string;
  pace: string;
}
export interface EventDetail extends EventSummary {
  revision: number;
  /** What Approve would put on the calendar, hashed; approve-plan sends it back (D-234). Null when the plan can't be
   * approved as it is. Absent in the demo data. */
  plan_sha256?: string | null;
  fields: EventFields;
  origins: Record<string, Provenance>;
  /** Open details left after planning, shown as notes; they do not block approval (F-592). Absent in the demo data. */
  plan_notes?: string[];
  /** The cabinet's answers, kept across edits and rebuilds. Absent in the demo data. */
  answers?: { question: string; answer: string }[];
  warnings?: Warning[];
  /** Absent in the demo data. */
  not_needed?: NotNeeded[];
  /** Each approval is its task (D-304). Open rule questions are plan notes, never tasks. */
  tasks: Task[];
  /** Tasks marked not needed for this event, restorable from the task list. Absent in older data. */
  dismissed_tasks?: Task[];
  proposal: ProposalAnswer[];
  drafts: Partial<Record<DraftType, Draft>>;
  /** Drafts this event does not need, with why; shown as a note with a Show button. Absent in older data. */
  hidden_drafts?: { type: DraftType; why: string }[];
  tips: Tip[];
  leaders: Leader[];
  route: string;
  agent_run?: AgentRun;
  approved_at?: string;
  approved_by?: string;
  after_event?: Record<string, string>;
}
export interface AgentStep {
  n: number;
  tool?: string;
  text: string;
  state: 'done' | 'running' | 'question' | 'not_done' | 'failed';
}
export interface AgentRun {
  run_id: string;
  status: 'working' | 'waiting_for_user' | 'limit_reached' | 'done' | 'stopped' | 'failed';
  steps: AgentStep[];
  steps_used: number;
  step_limit: number;
  cost_usd: number;
  cost_limit_usd?: number;
  event_id?: string;
  question?: { text: string; kind: 'details' | 'text' };
  details?: EventFields;
  origins?: Record<string, Provenance>;
  fallback?: boolean;
  infeasible?: { name: string; lead_time_days: number; earliest_date: string };
}
/** A General question that was about one of the club's events: the chat offers to file it there (C-69). */
export interface SuggestedEvent {
  event_id: string;
  title: string;
}
export type ChatReply = ChatReplyBody & { thread_id?: string; suggested_event?: SuggestedEvent };
export interface ChatThreadSummary {
  id: string;
  title: string;
  event_id: string | null;
  updated_at: string;
  messages: number;
}
export interface ChatThread {
  id: string;
  title: string;
  event_id: string | null;
  updated_at: string;
  messages: ChatMessage[];
}
type ChatReplyBody =
  | {
      kind: 'chat';
      known: false;
      text: string;
      basis: 'none';
      citations: [];
      ask?: null;
      look_in?: null;
      fallback?: boolean;
    }
  | {
      kind: 'answer';
      known: true;
      text: string;
      basis: 'verified' | 'single_source' | 'disputed';
      citations: Source[];
      event_source?: string;
      review_id?: string;
      fallback?: boolean;
    }
  | {
      kind: 'unknown';
      known: false;
      text: string;
      basis: 'none';
      ask: { who: string; role?: string | null };
      look_in?: string | null;
      fallback?: boolean;
    }
  | { kind: 'learned'; text: string; review_id: string };
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  reply?: ChatReply;
  feedback?: 'up' | 'down';
  /** A document added from the chat's + menu; `item_id` is set once the server has accepted it. */
  attachment?: { title: string; item_id?: string };
}
export type ReviewType = 'fact' | 'merge' | 'document' | 'plan' | 'rule';
/** A calendar task proposed from a checked OSA e-mail, waiting in Review (D-236). Nothing reaches the club calendar
 * until a person approves it: the mail's "From: OSA" line is text a forwarder can type. */
export interface MailDeadline {
  id: string;
  title: string;
  /** YYYY-MM-DD */
  date: string;
  owner_role: string;
  mail_id: string;
  mail_subject: string;
  forwarded_by: string;
}
/** The Review screen shows one list ('all'); the other filters stay for API callers. */
export type ReviewFilter = 'all' | 'facts' | 'documents' | 'plans';
export interface ReviewCard {
  id: string;
  type: ReviewType;
  title: string;
  statement: string;
  source: Source;
  group: string;
  kind: string;
  op?: 'create' | 'merge' | 'update' | 'contradiction' | 'retire';
  /** True when approving replaces a known fact (an update; a real conflict is one too, F-589). */
  updated?: boolean;
  alternative?: { statement: string; source: Source; valid_to?: string | null };
  event_id?: string;
  status: 'pending' | 'waiting_second_president' | 'approved' | 'rejected';
  opened_at?: string;
  decided_at?: string;
  warning?: string;
  outdated?: boolean;
  unlisted?: boolean;
  shared?: boolean;
  /** True on a Replace-old / Same-as card: the new version keeps the known fact's layer. */
  shared_locked?: boolean;
  /** End date (YYYY-MM-DD), or null when the fact never ends. Absent on cards from older servers. */
  valid_to?: string | null;
  /** Why ClubOps proposed this card, plain text. */
  why?: string;
  /** A rule's notice period in days (the longest one). */
  lead_time_days?: number;
  /** A rule's scope; null when ClubOps wasn't sure and the president must pick (F-522). Absent on facts. */
  applies_to?: 'event' | 'club' | 'both' | null;
}
export interface ReviewDecision {
  decision: string;
  shared?: boolean;
  edited_text?: string;
  /** YYYY-MM-DD sets the end date, '' clears it, absent keeps ClubOps' guess. */
  valid_to?: string;
  /** A rule's notice period in days; absent keeps ClubOps' guess. */
  lead_time_days?: number;
  /** A rule's scope: sent only when the president picked one other than ClubOps' (F-522, F-631). */
  applies_to?: 'event' | 'club' | 'both';
  reason?: string;
  opened_at: string;
  decided_at: string;
}
export interface CalendarItem {
  item_id: string;
  club_id?: string;
  event_id: string | null;
  task_id?: string;
  kind: 'event' | 'task';
  title: string;
  date: string;
  start?: string | null;
  end?: string | null;
  owner_role: Role | 'member' | 'all_cabinet';
  reminders?: {
    before_days?: number | null;
    on_day_at?: string | null;
    after_days?: number | null;
  }[];
  repeat_until_done?: boolean;
  link?: string | null;
  status: 'open' | 'done' | 'cancelled';
}
export interface CalendarData {
  items: CalendarItem[];
  connected: boolean;
  synced_at?: string;
}
export interface KnowledgeItem {
  file_status?:
    'saved' | 'extracting' | 'failed' | 'unsupported' | 'ready' | 'legacy' | 'unavailable';
  mime_type?: string;
  size_bytes?: number;
  sha256?: string;
  origin?: 'upload' | 'email';
  purpose?: string;
  note?: string;
  download_url?: string | null;
  item_id: string;
  title: string;
  statement: string;
  tab: KnowledgeTab;
  kind: string;
  scope: 'club' | 'aub';
  sources: Source[];
  last_checked: string;
  /** End date (YYYY-MM-DD), or null when the fact never ends. */
  valid_to?: string | null;
  last_used?: string;
  status: 'current' | 'may_be_outdated' | 'retired';
  triggers?: string;
  requirements?: string;
  lead_time_days?: number;
  /** A rule's scope (F-631); null when nobody picked one yet. Absent on facts. */
  applies_to?: 'event' | 'club' | 'both' | null;
  year?: string;
  contact?: { name: string; role: string; office: string; email?: string; phone?: string };
  offers?: string;
  last_event?: string;
  /** Contacts tab only: which section it belongs in. */
  section?: ContactSection;
  /** Documents tab only: the upload record and the approved facts learned from it (F-606). */
  uploaded_at?: string;
  uploaded_by?: string;
  facts_sent?: number;
  learned?: { item_id: string; title: string }[];
  history: { date: string; description: string; actor: string }[];
  used_in: { event_id: string; title: string }[];
  auto?: boolean;
}
export interface HandoverGuide {
  role: Role;
  sections: { title: string; entries: { text: string; source: Source; sources?: Source[] }[] }[];
  gaps: { topic: string; ask: string; look_in: string; question?: string }[];
  signed_off_at?: string;
  signed_off_by?: string;
}
export interface HandoverOverviewTask {
  task_id: string;
  event_id: string;
  event: string;
  title: string;
  due: string;
  state: TaskState;
}
/** One cabinet role: what is still open and moves to the next officer (read-only, no model call). */
export interface HandoverOverviewRole {
  role: Role;
  name: string;
  events: { event_id: string; title: string; start: string; status: EventStatus }[];
  tasks: HandoverOverviewTask[];
  approvals: HandoverOverviewTask[];
  knowledge: {
    count: number;
    expiring: { item_id: string; title: string; valid_to: string; days_left: number }[];
  };
  needs_interview: boolean;
}
export interface HandoverOverview {
  as_of: string;
  roles: HandoverOverviewRole[];
}
export interface Usage {
  month: string;
  cost_usd: number;
  calls: number;
  calls_label?: string;
  run_metrics?: {
    recorded_runs: number;
    successful_plans: number;
    failed_runs: number;
    cost_per_successful_plan: number | null;
  };
  trace_metrics_available?: boolean;
  trace_metrics?: {
    name: string;
    calls: number;
    tokens_in: number;
    tokens_out: number;
    latency_ms: number;
    retries: number;
    failures: number;
    cost_usd: number;
  }[];
  metrics_note?: string;
  most_expensive_feature: string;
  by_feature: { name: string; calls: number; cost_usd: number }[];
}
export interface SetupStep {
  question: string;
  index: number;
  total: number;
  done: boolean;
  rules_count: number;
}
export interface Workspace {
  handover_interviews?: Partial<Record<Role, HandoverInterview>>;
  turnover?: TurnoverState;
  events: EventDetail[];
  review: ReviewCard[];
  knowledge: KnowledgeItem[];
  members: Member[];
  runs: Record<string, AgentRun & { polls?: number; phase?: string }>;
  connected: boolean;
  usage: Usage;
  setup_index: number;
  setup_complete: boolean;
  signoffs: Partial<Record<Role, string>>;
  signoff_versions?: Partial<Record<Role, string>>;
  feedback?: { id: string; value: string; reason: string; recorded_at: string }[];
  club_tasks?: Record<string, TaskState>;
}
