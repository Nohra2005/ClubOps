import type { CalendarItem } from './api/types';

/** Published event-task prefix: event title [last six of id]: task title. */
export function calendarTitle(item: CalendarItem): string {
  if (item.kind !== 'task' || !item.event_id) return item.title;
  const marker = ` [${item.event_id.slice(-6)}]: `;
  const split = item.title.indexOf(marker);
  if (split < 0) return item.title;
  return `${item.title.slice(split + marker.length)} · ${item.title.slice(0, split)}`;
}
