import {
  readInvites,
  readPreview,
  type HandoverInvite,
  type InvitePreview,
} from '../handover/invites';
import { readRoles, type RoleInput } from '../roles/model';
import type { TurnoverAction, TurnoverState } from '../turnover/model';
import { readMeTerm, readTurnover, turnoverRequest } from '../turnover/http';
import {
  readInterview,
  type HandoverInterview,
  type InterviewSubmission,
} from '../handover/interview';
import {
  readCalendarSync,
  readGoogleConnection,
  readGoogleAuthorization,
  readInboxFetch,
  type GoogleService,
} from './google-connections';
import type {
  AgentRun,
  CalendarData,
  ChatReply,
  ChatThread,
  ChatThreadSummary,
  Draft,
  DraftTone,
  DraftType,
  EventDetail,
  EventFields,
  EventSummary,
  HandoverGuide,
  HandoverOverview,
  KnowledgeItem,
  KnowledgeTab,
  LateTask,
  Me,
  Member,
  NewTask,
  MailDeadline,
  ReviewCard,
  ReviewDecision,
  ReviewFilter,
  Role,
  SetupStep,
  Task,
  Usage,
} from './types';

import { ApiError } from './errors';
import { readMe } from './session-response';
import {
  isAdminMe,
  readActivityList,
  readAdminGmail,
  readAdminMe,
  readClub,
  readClubDetail,
  readClubs,
  readOverview,
  readRequest,
  readRequests,
} from '../admin/model';
import { readLogoResult } from './branding';
import { readModelKey } from './model-key';
import { readSkippedEmail, readWaitingEmail } from '../inbox/http-metadata';
import { readInboxCapture, readRestoreAcknowledgement, validRestoreDate } from './action-responses';
import {
  readAgentRun,
  readAnswer,
  readChatThread,
  readChatThreads,
  readDraft,
  readRunStart,
  readSetupStep,
} from './contract-responses';
export { ApiError } from './errors';
export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  // 'plain': the server wrote the error for people (drafts, proposal answers, F-608), so show its words.
  publicErrorDetail?: 'restore' | 'inbox-fetch' | 'plain';
}
const PLAIN_ERROR_STATUSES = [404, 409, 422, 502, 503, 504];
const GENERIC_ERROR = "ClubOps couldn't finish this. Your edits are still on this page.";
export function originalUrl(id: string, image = false) {
  const base = (import.meta.env.VITE_API_BASE ?? '/api').replace(/\/$/, '');
  return `${base}/documents/${encodeURIComponent(id)}/${image ? 'image' : 'download'}`;
}
export function expenseSheetUrl(eventId: string) {
  const base = (import.meta.env.VITE_API_BASE ?? '/api').replace(/\/$/, '');
  return `${base}/events/${encodeURIComponent(eventId)}/expense-form.xlsx`;
}
export type Transport = (path: string, options?: RequestOptions) => Promise<unknown>;

export class ApiClient {
  constructor(
    private transport: Transport,
    readonly mode: 'demo' | 'http',
  ) {}
  private request<T>(path: string, options?: RequestOptions): Promise<T> {
    return this.transport(path, options) as Promise<T>;
  }
  private post<T>(path: string, body?: unknown) {
    return this.request<T>(path, { method: 'POST', body });
  }
  /** A POST whose refusals are written for people by the server (422, 409): show its words, not the generic line. */
  private postPlain<T>(path: string, body?: unknown) {
    return this.request<T>(path, { method: 'POST', body, publicErrorDetail: 'plain' });
  }
  private extension<T>(action: string, body?: unknown): Promise<T> {
    if (this.mode !== 'demo')
      return Promise.reject(
        new ApiError('This action is not available yet. Your changes are still on this page.', 501),
      );
    return this.post<T>(`/__ui/${action}`, body);
  }
  /** C-39: the server's term, draft, history and permissions (HTTP), or the synthetic demo lifecycle. */
  async turnover(): Promise<TurnoverState> {
    if (this.mode !== 'http') return this.request<TurnoverState>('/__ui/turnover');
    return readTurnover(await this.request<unknown>('/turnover'));
  }
  async changeTurnover(action: TurnoverAction): Promise<TurnoverState> {
    if (this.mode !== 'http') return this.extension<TurnoverState>('turnover', action);
    if (action.kind === 'acknowledge')
      throw new ApiError('Acknowledge from your workspace introduction.', 422);
    const { method, path, body } = turnoverRequest(action);
    return readTurnover(
      await this.request<unknown>(path, { method, body, publicErrorDetail: 'plain' }),
    );
  }
  /** One officer's acknowledgment of their active term, scoped by the server to the signed-in session. */
  async acknowledgeTerm(id: string) {
    if (this.mode !== 'http') {
      await this.extension<TurnoverState>('turnover', { kind: 'acknowledge', id });
      return;
    }
    const { path, body } = turnoverRequest({ kind: 'acknowledge', id });
    const term = readMeTerm(
      await this.request<unknown>(path, { method: 'POST', body, publicErrorDetail: 'plain' }),
    );
    if (!term?.acknowledged || term.id !== id)
      throw new ApiError('Your acknowledgment was not confirmed. Try again.', 502);
  }
  async me() {
    const value = await this.request<unknown>('/me');
    if (this.mode === 'http' && isAdminMe(value)) {
      // J-38: the admin session has no club; its home is the admin dashboard.
      if (typeof window !== 'undefined') window.location.assign('/admin');
      return new Promise<Me>(() => {});
    }
    return this.mode === 'http' ? readMe(value) : (value as Me);
  }
  // ------------------------------------------------------------ J-38: platform admin (live only)
  private admin<T>(path: string, options: RequestOptions = {}): Promise<T> {
    if (this.mode !== 'http')
      return Promise.reject(
        new ApiError(
          'The admin dashboard works with the live server only. It has no demo data.',
          501,
        ),
      );
    return this.request<T>(`/admin${path}`, { publicErrorDetail: 'plain', ...options });
  }
  async adminMe() {
    return readAdminMe(await this.admin<unknown>('/me'));
  }
  async adminOverview() {
    return readOverview(await this.admin<unknown>('/overview'));
  }
  async adminRequests(status: 'pending' | 'decided') {
    return readRequests(await this.admin<unknown>(`/requests?status=${status}`));
  }
  async approveClubRequest(id: string) {
    return readRequest(
      await this.admin<unknown>(`/requests/${encodeURIComponent(id)}/approve`, {
        method: 'POST',
        body: { test_user_confirmed: true },
      }),
    );
  }
  async rejectClubRequest(id: string, reason: string) {
    return readRequest(
      await this.admin<unknown>(`/requests/${encodeURIComponent(id)}/reject`, {
        method: 'POST',
        body: { reason },
      }),
    );
  }
  async resendDecision(id: string) {
    return readRequest(
      await this.admin<unknown>(`/requests/${encodeURIComponent(id)}/resend`, { method: 'POST' }),
    );
  }
  async adminClubs(status: 'active' | 'archived') {
    return readClubs(await this.admin<unknown>(`/clubs?status=${status}`));
  }
  async adminClub(id: string) {
    return readClubDetail(await this.admin<unknown>(`/clubs/${encodeURIComponent(id)}`));
  }
  async renameClub(id: string, name: string) {
    return readClub(
      await this.admin<unknown>(`/clubs/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: { name },
      }),
    );
  }
  async archiveClub(id: string, reason: string) {
    return readClub(
      await this.admin<unknown>(`/clubs/${encodeURIComponent(id)}/archive`, {
        method: 'POST',
        body: { reason },
      }),
    );
  }
  async restoreClub(id: string) {
    return readClub(
      await this.admin<unknown>(`/clubs/${encodeURIComponent(id)}/restore`, { method: 'POST' }),
    );
  }
  async removeClubMember(clubId: string, memberId: string, reason: string) {
    await this.admin<unknown>(
      `/clubs/${encodeURIComponent(clubId)}/members/${encodeURIComponent(memberId)}`,
      { method: 'DELETE', body: { reason } },
    );
  }
  async adminActivity() {
    return readActivityList(await this.admin<unknown>('/activity'));
  }
  async adminGmail() {
    return readAdminGmail(await this.admin<unknown>('/gmail'));
  }
  /** J-38: the requester's own newest club request, for the Login page. ``null`` when there is none. */
  async myClubRequest(proof: { credential: string } | { email: string }) {
    if (this.mode !== 'http') return null;
    try {
      const value = await this.post<unknown>('/clubs/requests/mine', proof);
      const data = (value ?? {}) as Record<string, unknown>;
      const status = data.status;
      if (status !== 'pending' && status !== 'approved' && status !== 'rejected') return null;
      return {
        status,
        club_name: typeof data.club_name === 'string' ? data.club_name : '',
        reason: typeof data.reason === 'string' ? data.reason : null,
      } as const;
    } catch {
      return null;
    }
  }
  async saveClubLogo(file: File, clubId: string) {
    const body = new FormData();
    body.append('file', file);
    return readLogoResult(
      await this.request('/club/logo', {
        method: 'POST',
        body,
        publicErrorDetail: 'plain',
      }),
      clubId,
    );
  }
  async removeClubLogo(clubId: string) {
    return readLogoResult(
      await this.request('/club/logo', {
        method: 'DELETE',
        publicErrorDetail: 'plain',
      }),
      clubId,
    );
  }
  signInGoogle(credential: string, as?: 'president' | 'admin') {
    if (this.mode !== 'http')
      return Promise.reject(new ApiError('Use the demo workspace to preview ClubOps.', 501));
    if (!credential.trim())
      return Promise.reject(new ApiError('Please choose a Google account to continue.', 422));
    return this.post<unknown>('/auth/google', as ? { credential, as } : { credential });
  }
  signInDev(email: string, as?: 'president' | 'admin') {
    if (this.mode !== 'http' || !email.trim())
      return Promise.reject(new ApiError('Enter a local cabinet test email.', 422));
    return this.post<unknown>(
      '/auth/dev',
      as ? { email: email.trim(), as } : { email: email.trim() },
    );
  }
  logout() {
    if (this.mode !== 'http') return Promise.resolve();
    return this.post<unknown>('/auth/logout');
  }
  events() {
    return this.request<EventSummary[]>('/events');
  }
  lateTasks() {
    return this.request<LateTask[]>('/tasks/late');
  }
  async modelKey() {
    return readModelKey(await this.request<unknown>('/model-key'));
  }
  async saveModelKey(key: string) {
    return readModelKey(await this.post<unknown>('/model-key', { key }));
  }
  async removeModelKey() {
    return readModelKey(await this.request<unknown>('/model-key', { method: 'DELETE' }));
  }
  async googleConnection(service: GoogleService) {
    return readGoogleConnection(
      await this.request<unknown>(service === 'calendar' ? '/calendar/connection' : '/inbox/gmail'),
      service,
    );
  }
  async connectGoogle(service: GoogleService) {
    return readGoogleAuthorization(
      await this.post<unknown>(
        service === 'calendar' ? '/calendar/connect' : '/inbox/gmail/connect',
      ),
    );
  }
  async disconnectGoogle(service: GoogleService) {
    const value = await this.request<unknown>(
      service === 'calendar' ? '/calendar/connect' : '/inbox/gmail/connect',
      { method: 'DELETE' },
    );
    if (value !== undefined)
      throw new ApiError(
        'Disconnect result was not confirmed. Refresh status before trying again.',
        502,
      );
  }
  /** Free check of the Gmail inbox. `auto` is the page's own 30 s check; the server shares it between open pages. */
  async fetchInbox(auto = false) {
    return readInboxFetch(
      await this.request<unknown>(auto ? '/inbox/fetch?auto=1' : '/inbox/fetch', {
        method: 'POST',
        publicErrorDetail: 'inbox-fetch',
      }),
    );
  }
  async inbox() {
    if (this.mode !== 'http')
      throw new ApiError('Use the disclosed demo Inbox to practice with synthetic email.', 501);
    return readWaitingEmail(await this.request<unknown>('/inbox'));
  }
  async readInbox() {
    if (this.mode !== 'http')
      throw new ApiError('Use the disclosed demo Inbox to practice with synthetic email.', 501);
    return readWaitingEmail(await this.request<unknown>('/inbox/read'));
  }
  async skippedInbox() {
    if (this.mode !== 'http')
      throw new ApiError('Use the disclosed demo Inbox to practice with synthetic email.', 501);
    return readSkippedEmail(await this.request<unknown>('/inbox/skipped'));
  }
  /** Release an e-mail skipped only because its sender is not on the OSA list. Free; nothing is read (D-136). */
  async allowInbox(id: string) {
    if (this.mode !== 'http' || !id.trim())
      throw new ApiError('Choose a skipped email from the server Inbox.', 422);
    try {
      await this.post<unknown>(`/inbox/${encodeURIComponent(id)}/allow`);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404)
        throw new ApiError(
          'This email cannot be released. Run the free fetch again and refresh Inbox.',
          404,
        );
      throw error;
    }
  }
  async captureInbox(id: string) {
    if (this.mode !== 'http' || !id.trim())
      throw new ApiError('Choose a waiting email from the server Inbox.', 422);
    try {
      return readInboxCapture(await this.post<unknown>(`/inbox/${encodeURIComponent(id)}/capture`));
    } catch (error) {
      if (error instanceof ApiError && [404, 409].includes(error.status))
        throw new ApiError(
          'This email is not ready, is already being read, or is no longer waiting. Refresh Inbox before deciding again.',
          error.status,
        );
      throw error;
    }
  }
  async restoreFact(id: string, validTo: string | null) {
    if (this.mode !== 'http' || !id.trim() || !validRestoreDate(validTo))
      throw new ApiError('Choose an expired club fact and a valid end date, or no end date.', 422);
    return readRestoreAcknowledgement(
      await this.request<unknown>(`/knowledge/${encodeURIComponent(id)}/restore`, {
        method: 'POST',
        body: { valid_to: validTo },
        publicErrorDetail: 'restore',
      }),
      id,
    );
  }
  event(id: string) {
    return this.request<EventDetail>(`/events/${encodeURIComponent(id)}`);
  }
  async plan(description: string) {
    const value = await this.post<unknown>('/events/plan', { description });
    return this.mode === 'http' ? readRunStart(value) : (value as { run_id: string });
  }
  async run(id: string, signal?: AbortSignal) {
    const value = await this.request<unknown>(`/runs/${encodeURIComponent(id)}`, { signal });
    return this.mode === 'http' ? readAgentRun(value, id) : (value as AgentRun);
  }
  async answerRun(id: string, text: string) {
    const value = await this.post<unknown>(`/runs/${encodeURIComponent(id)}/answer`, { text });
    return this.mode === 'http' ? readAgentRun(value, id) : (value as AgentRun);
  }
  editEvent(id: string, fields: Partial<EventFields>) {
    return this.request<EventDetail>(`/events/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: { fields },
    });
  }
  async rebuild(id: string) {
    const value = await this.post<unknown>(`/events/${encodeURIComponent(id)}/rebuild`);
    return this.mode === 'http' ? readRunStart(value) : (value as { run_id: string });
  }
  /** `planSha256`: the `plan_sha256` of the plan as shown; the server refuses (409) if the plan changed since. */
  approvePlan(id: string, revision: number, planSha256?: string | null, repeatWeeks = 0) {
    return this.post<EventDetail>(`/events/${encodeURIComponent(id)}/approve-plan`, {
      revision,
      ...(planSha256 ? { plan_sha256: planSha256 } : {}),
      ...(repeatWeeks > 0 ? { repeat_weeks: repeatWeeks } : {}),
    });
  }
  cancelEvent(id: string) {
    return this.post<EventDetail>(`/events/${encodeURIComponent(id)}/cancel`);
  }
  async deleteEvent(id: string) {
    const value = await this.request<unknown>(`/events/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
    if (value !== undefined)
      throw new ApiError('Delete was not confirmed. Reload the list before trying again.', 502);
  }
  /** `needed: false` dismisses a task as not needed for this event; `true` restores it (D-304, F-652). */
  task(id: string, fields: Partial<Pick<Task, 'state' | 'owner_role'>> & { needed?: boolean }) {
    return this.request<Task>(`/tasks/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: fields,
      publicErrorDetail: 'plain',
    });
  }
  addTask(eventId: string, task: NewTask) {
    return this.request<Task>(`/events/${encodeURIComponent(eventId)}/tasks`, {
      method: 'POST',
      body: task,
      publicErrorDetail: 'plain',
    });
  }
  async draft(id: string, type: DraftType, instruction?: string, tone: DraftTone = 'usual') {
    try {
      const value = await this.request<unknown>(
        `/events/${encodeURIComponent(id)}/drafts/${type}`,
        { method: 'POST', body: { instruction, tone }, publicErrorDetail: 'plain' },
      );
      return this.mode === 'http' ? readDraft(value, id, type) : (value as Draft);
    } catch (error) {
      // The server's own plain-words reason is kept (F-608); only an unexplained failure gets the status.
      if (error instanceof ApiError && error.status >= 500 && error.message === GENERIC_ERROR)
        throw new ApiError(
          `The draft service could not complete this request (HTTP ${error.status}). Nothing was sent. Please try again.`,
          error.status,
        );
      throw error;
    }
  }
  afterEvent(id: string, answers: Record<string, string>) {
    return this.post<{ draft: Draft; review_count: number }>(
      `/events/${encodeURIComponent(id)}/after-event`,
      { answers },
    );
  }
  async ask(text: string, options: { threadId?: string | null; eventId?: string | null } = {}) {
    const value = await this.post<unknown>('/chat/ask', {
      text,
      ...(options.threadId ? { thread_id: options.threadId } : {}),
      ...(options.eventId ? { event_id: options.eventId } : {}),
    });
    return this.mode === 'http' ? readAnswer(value) : (value as ChatReply);
  }
  async teach(text: string, options: { threadId?: string | null; eventId?: string | null } = {}) {
    const value = await this.post<unknown>('/chat/teach', {
      text,
      ...(options.threadId ? { thread_id: options.threadId } : {}),
      ...(options.eventId ? { event_id: options.eventId } : {}),
    });
    return this.mode === 'http' ? readAnswer(value) : (value as ChatReply);
  }
  /** The signed-in member's saved conversations in one space: an event, or General when `null`. */
  async chatThreads(eventId: string | null): Promise<ChatThreadSummary[]> {
    const query = eventId ? `?event_id=${encodeURIComponent(eventId)}` : '';
    const value = await this.request<unknown>(`/chat/threads${query}`);
    return this.mode === 'http' ? readChatThreads(value) : (value as ChatThreadSummary[]);
  }
  async chatThread(id: string): Promise<ChatThread> {
    const value = await this.request<unknown>(`/chat/threads/${encodeURIComponent(id)}`);
    return this.mode === 'http' ? readChatThread(value) : (value as ChatThread);
  }
  /** File a conversation under one of the club's events, or back under General with `null` (C-69). */
  async moveChatThread(id: string, eventId: string | null): Promise<ChatThreadSummary> {
    const value = await this.request<unknown>(`/chat/threads/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: { event_id: eventId },
    });
    return this.mode === 'http' ? readChatThreads([value])[0] : (value as ChatThreadSummary);
  }
  async deleteChatThread(id: string) {
    await this.request<unknown>(`/chat/threads/${encodeURIComponent(id)}`, { method: 'DELETE' });
  }
  review(filter: ReviewFilter = 'all') {
    return this.request<ReviewCard[]>(`/review?filter=${filter}`);
  }
  decide(id: string, decision: ReviewDecision) {
    return this.post<ReviewCard>(`/review/${encodeURIComponent(id)}`, decision);
  }
  /** Calendar tasks proposed from OSA mail, waiting for a person (D-236). */
  mailDeadlines() {
    return this.request<MailDeadline[]>('/review/deadlines');
  }
  /** Approve puts exactly this task on the club calendar; reject drops it. */
  decideMailDeadline(id: string, decision: 'approve' | 'reject') {
    return this.postPlain<{ id: string; status: 'approved' | 'rejected' }>(
      `/review/deadlines/${encodeURIComponent(id)}`,
      { decision },
    );
  }
  calendar(month: string) {
    return this.request<CalendarData>(`/calendar?month=${month}`);
  }
  async calendarSync() {
    return readCalendarSync(await this.request<unknown>('/calendar/sync'));
  }
  async retryCalendarSync() {
    return readCalendarSync(await this.post<unknown>('/calendar/sync'));
  }
  knowledge(tab: KnowledgeTab | '', q = '') {
    return this.request<KnowledgeItem[]>(`/knowledge?tab=${tab}&q=${encodeURIComponent(q)}`);
  }
  fact(id: string) {
    return this.request<KnowledgeItem>(`/knowledge/${encodeURIComponent(id)}`);
  }
  handover(role: Role) {
    return this.request<HandoverGuide>(`/handover/${role}`);
  }
  /** HTTP only: demo data has no open-work summary yet, so the panel stays hidden there. */
  async handoverOverview(): Promise<HandoverOverview | null> {
    if (this.mode === 'demo') return null;
    return this.request<HandoverOverview>('/handover-overview');
  }
  async handoverInterviews(): Promise<HandoverInterview[]> {
    if (this.mode === 'demo') return this.request<HandoverInterview[]>('/__ui/handover-interviews');
    return this.request<HandoverInterview[]>('/handover-interviews');
  }
  /** `member` picks one officer when two share a task role; the server gives an officer only their own. */
  async handoverInterview(role: Role, club: string, member?: string) {
    const query = member ? `?member_id=${encodeURIComponent(member)}` : '';
    const value = await this.request<unknown>(
      this.mode === 'demo'
        ? `/__ui/handover-interviews/${role}`
        : `/handover-interviews/${role}${query}`,
    );
    return readInterview(value ?? null, club, role);
  }
  async startHandover(role: Role, member_id: string, club: string, retry = false, due?: string) {
    const body = { role, member_id, retry, ...(due ? { due } : {}) };
    const value =
      this.mode === 'demo'
        ? await this.extension<unknown>('handover-interviews/start', body)
        : await this.post<unknown>('/handover-interviews/start', body);
    const interview = readInterview(value, club, role);
    if (!interview)
      throw new ApiError('The handover start was not confirmed. Check its saved status.', 502);
    return interview;
  }
  /** The president takes back an unanswered handover, and its calendar note with it. */
  async cancelHandover(role: Role, interviewId: string) {
    if (this.mode !== 'http')
      throw new ApiError('Cancelling is only available in the live app.', 501);
    await this.post<unknown>(`/handover-interviews/${role}/cancel`, { interview_id: interviewId });
  }
  /** Hand over: invites the successor by e-mail. The role changes hands when they sign in with that account. */
  async inviteSuccessor(role: Role, interviewId: string, name: string, email: string) {
    if (this.mode !== 'http')
      throw new ApiError('Handing over is only available in the live app.', 501);
    const value = await this.postPlain<{
      invited?: boolean;
      email_sent?: boolean;
      link?: string | null;
    }>(`/handover-interviews/${role}/hand-over`, { interview_id: interviewId, name, email });
    if (!value || value.invited !== true)
      throw new ApiError(
        'The invitation was not confirmed. Check the cabinet before trying again.',
        502,
      );
    return { emailSent: value.email_sent === true, link: value.link ?? null };
  }
  /** Invitations for the president (all) or the officer being replaced (theirs). HTTP only. */
  async handoverInvites(): Promise<HandoverInvite[]> {
    if (this.mode !== 'http') return [];
    return readInvites(await this.request<unknown>('/handover-invites'));
  }
  async cancelInvite(inviteId: string) {
    await this.postPlain<unknown>(`/handover-invites/${encodeURIComponent(inviteId)}/cancel`);
  }
  /** An invitation accepted before D-227: the role changes hands and the outgoing officer's session ends. */
  async leaveInvite(inviteId: string) {
    const value = await this.postPlain<{ left?: boolean; session_ended?: boolean }>(
      `/handover-invites/${encodeURIComponent(inviteId)}/leave`,
    );
    if (!value || value.left !== true)
      throw new ApiError('Leaving was not confirmed. Check the cabinet before trying again.', 502);
    return { sessionEnded: value.session_ended === true };
  }
  async invitePreview(token: string): Promise<InvitePreview> {
    return readPreview(
      await this.request<unknown>(`/handover-invites/preview?token=${encodeURIComponent(token)}`),
    );
  }
  async acceptInvite(token: string, credential: string): Promise<InvitePreview> {
    return readPreview(
      await this.postPlain<unknown>('/handover-invites/accept', { token, credential }),
    );
  }
  async sendHandover(role: Role, club: string, submission: InterviewSubmission) {
    const value =
      this.mode === 'demo'
        ? await this.extension<unknown>(`handover-interviews/${role}/answers`, submission)
        : await this.post<unknown>(`/handover-interviews/${role}/answers`, submission);
    const interview = readInterview(value, club, role);
    if (!interview)
      throw new ApiError('Sending was not confirmed. Your answers are still here.', 502);
    return interview;
  }
  async clubRoles() {
    return readRoles(await this.request<unknown>('/roles'));
  }
  createClubRole(input: RoleInput) {
    return this.post<unknown>('/roles', input);
  }
  updateClubRole(key: string, input: RoleInput) {
    return this.request<unknown>(`/roles/${encodeURIComponent(key)}`, {
      method: 'PATCH',
      body: input,
    });
  }
  deleteClubRole(key: string) {
    return this.request<void>(`/roles/${encodeURIComponent(key)}`, { method: 'DELETE' });
  }
  async requestClub(input: { name: string; club_name: string; credential: string }) {
    const result = await this.post<unknown>('/clubs/requests', input);
    if (
      !result ||
      typeof result !== 'object' ||
      typeof (result as { id?: unknown }).id !== 'string' ||
      !(result as { id: string }).id.trim() ||
      (result as { status?: unknown }).status !== 'pending'
    ) {
      throw new ApiError(
        'The club request was not confirmed. Check with the ClubOps admin before trying again.',
        502,
      );
    }
    return result;
  }
  cabinet() {
    return this.request<Member[]>('/cabinet');
  }
  addMember(member: Omit<Member, 'member_id'> | { name: string; email: string; role_key: string }) {
    return this.postPlain<Member>('/cabinet', member);
  }
  removeMember(id: string) {
    return this.request<void>('/cabinet', { method: 'DELETE', body: { member_id: id } });
  }
  upload(file: File) {
    if (this.mode === 'http') {
      if (file.size > 10 * 1024 * 1024)
        return Promise.reject(new ApiError('Choose a document no larger than 10 MB.', 413));
    }
    const body = new FormData();
    body.append('file', file);
    return this.request<KnowledgeItem>('/documents', {
      method: 'POST',
      body,
      publicErrorDetail: 'plain',
    });
  }
  readDocument(id: string) {
    return this.request<KnowledgeItem>(`/documents/${encodeURIComponent(id)}/extract`, {
      method: 'POST',
      publicErrorDetail: 'plain',
    });
  }
  selectLogo(id: string) {
    return this.post(`/documents/${encodeURIComponent(id)}/logo`);
  }
  usage() {
    return this.request<Usage>('/usage');
  }
  async setup(answer?: string): Promise<SetupStep> {
    return readSetupStep(
      await this.post<unknown>('/setup/next', answer === undefined ? {} : { answer }),
    );
  }
  saveProposal(event_id: string, field_id: string, value: string) {
    if (this.mode === 'http')
      return this.request(
        `/events/${encodeURIComponent(event_id)}/proposal/${encodeURIComponent(field_id)}`,
        { method: 'PUT', body: { value }, publicErrorDetail: 'plain' },
      );
    return this.extension('proposal', { event_id, field_id, value });
  }
  saveDraft(event_id: string, type: DraftType, text: string) {
    if (this.mode === 'http')
      return this.request(`/events/${encodeURIComponent(event_id)}/drafts/${type}`, {
        method: 'PUT',
        body: { text },
        publicErrorDetail: 'plain',
      });
    return this.extension('draft', { event_id, type, text });
  }
  saveLeaders(event_id: string, leaders: EventDetail['leaders'], route: string) {
    return this.extension('leaders', { event_id, leaders, route });
  }
  feedback(id: string, value: string, reason: string) {
    return this.extension('feedback', { id, value, reason });
  }
  suggestEdit(
    item_id: string,
    text: string,
    lead_time_days?: number,
    applies_to?: 'event' | 'club' | 'both',
  ) {
    const change = {
      text,
      ...(lead_time_days === undefined ? {} : { lead_time_days }),
      ...(applies_to === undefined ? {} : { applies_to }),
    };
    if (this.mode === 'http')
      return this.post(`/knowledge/${encodeURIComponent(item_id)}/edit`, change);
    return this.extension('knowledge-edit', { item_id, ...change });
  }
  undoFact(item_id: string) {
    if (this.mode === 'http') return this.post(`/knowledge/${encodeURIComponent(item_id)}/undo`);
    return this.extension('knowledge-undo', { item_id });
  }
  retire(item_id: string) {
    if (this.mode === 'http') return this.post(`/knowledge/${encodeURIComponent(item_id)}/retire`);
    return this.extension('knowledge-retire', { item_id });
  }
  signOff(role: Role) {
    return this.extension('handover-signoff', { role });
  }
  google(connected: boolean) {
    return this.extension('google', { connected });
  }
  changeRole(member_id: string, role: Role) {
    return this.extension('member-role', { member_id, role });
  }
  async continueRun(run_id: string) {
    if (this.mode === 'http') {
      const value = await this.post<unknown>(`/runs/${encodeURIComponent(run_id)}/continue`);
      return { run_id: readAgentRun(value, run_id).run_id };
    }
    return this.extension<{ run_id: string }>('run-continue', { run_id });
  }
  stopRun(run_id: string) {
    return this.extension('run-stop', { run_id });
  }
}

export function httpTransport(base = '/api'): Transport {
  return async (path, options = {}) => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 65_000);
    const abort = () => controller.abort();
    options.signal?.addEventListener('abort', abort, { once: true });
    if (options.signal?.aborted) controller.abort();
    try {
      const form = options.body instanceof FormData;
      const method = options.method ?? 'GET';
      const response = await fetch(`${base.replace(/\/$/, '')}${path}`, {
        method,
        credentials: 'include',
        headers: {
          ...(method !== 'GET' ? { 'X-Requested-With': 'ClubOps' } : {}),
          ...(options.body && !form ? { 'Content-Type': 'application/json' } : {}),
        },
        body: options.body
          ? form
            ? (options.body as FormData)
            : JSON.stringify(options.body)
          : undefined,
        signal: controller.signal,
      });
      if (typeof window !== 'undefined') window.dispatchEvent(new Event('clubops-reachable'));
      if (!response.ok) {
        let explanation: string | undefined;
        if (
          ((options.publicErrorDetail === 'restore' &&
            [403, 404, 409, 422].includes(response.status)) ||
            (options.publicErrorDetail === 'inbox-fetch' &&
              path.startsWith('/inbox/fetch') &&
              response.status === 409) ||
            (options.publicErrorDetail === 'plain' &&
              PLAIN_ERROR_STATUSES.includes(response.status))) &&
          response.headers.get('content-type')?.includes('application/json')
        ) {
          try {
            const body: unknown = await response.json();
            const detail =
              body && typeof body === 'object' && !Array.isArray(body)
                ? (body as Record<string, unknown>).detail
                : undefined;
            if (typeof detail === 'string' && detail.trim() && detail.length <= 1000)
              explanation = detail;
          } catch {
            /* Keep the ordinary status message for unreadable errors. */
          }
        }
        // A session that ended (turnover, expiry) sends the person to sign in, not to inline errors (F-698).
        if (response.status === 401 && !path.startsWith('/auth/') && typeof window !== 'undefined')
          window.dispatchEvent(new Event('clubops-signed-out'));
        throw new ApiError(
          explanation ??
            (response.status === 401
              ? 'Please sign in to continue.'
              : response.status === 403
                ? "You don't have permission for this action."
                : response.status === 409
                  ? 'This item changed. Reload it before approving.'
                  : response.status === 501
                    ? 'This feature is not connected to the server yet. Your edits are still here.'
                    : GENERIC_ERROR),
          response.status,
        );
      }
      if (response.status === 204) return undefined;
      if (!response.headers.get('content-type')?.includes('application/json'))
        throw new ApiError('ClubOps returned an unreadable response. Please try again.', 502);
      return await response.json();
    } catch (error) {
      if (error instanceof ApiError) throw error;
      if (options.signal?.aborted) throw new DOMException('Cancelled', 'AbortError');
      throw new ApiError(
        controller.signal.aborted
          ? 'This took too long. Your edits are still here. Try again.'
          : "Can't reach ClubOps. Your edits are kept on this page.",
        0,
        controller.signal.aborted,
      );
    } finally {
      clearTimeout(timeout);
      options.signal?.removeEventListener('abort', abort);
    }
  };
}
