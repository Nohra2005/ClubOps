import { useEffect } from 'react';
import { useApp } from '../AppContext';
import { BRIDGE_CHANNEL, PREVIEW_EXTENSION_ID } from './protocol';
import { extensionRead } from './transfer';

export const extensionId = import.meta.env.VITE_OSA_EXTENSION_ID || PREVIEW_EXTENSION_ID;
type RuntimeWindow = Window & {
  chrome?: {
    runtime?: {
      lastError?: { message?: string };
      sendMessage: (
        id: string,
        message: unknown,
        callback: (reply: { ok?: boolean; error?: string } | undefined) => void,
      ) => void;
    };
  };
};

export function extensionCommand(type: 'PING' | 'OPEN_FORM', eventId?: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const runtime = (window as RuntimeWindow).chrome?.runtime;
    if (!runtime || !/^[a-p]{32}$/.test(extensionId)) {
      reject(new Error('Install the ClubOps form filler in Chrome, then refresh this page.'));
      return;
    }
    const timer = setTimeout(
      () => reject(new Error('The form filler did not respond. Retry.')),
      8000,
    );
    try {
      runtime.sendMessage(extensionId, { type, eventId }, (reply) => {
        clearTimeout(timer);
        if (runtime.lastError || !reply?.ok)
          reject(new Error(reply?.error || 'Install the form filler, then refresh ClubOps.'));
        else resolve();
      });
    } catch {
      clearTimeout(timer);
      reject(new Error('The form filler is unavailable. Refresh ClubOps.'));
    }
  });
}

export function OsaAppBridge() {
  const { api, me, signedOut, signingOut } = useApp();
  useEffect(() => {
    let active = true;
    const receive = async (event: MessageEvent) => {
      const data = event.data;
      if (
        event.source !== window ||
        event.origin !== location.origin ||
        data?.channel !== BRIDGE_CHANNEL ||
        data.direction !== 'to-app' ||
        typeof data.id !== 'string' ||
        data.id.length > 80 ||
        !['LIST_EVENTS', 'PREPARE_EVENT'].includes(data.request?.type)
      )
        return;
      const reply = (body: unknown) => {
        if (active)
          window.postMessage(
            { channel: BRIDGE_CHANNEL, direction: 'from-app', id: data.id, ...(body as object) },
            location.origin,
          );
      };
      try {
        if (signedOut || signingOut) throw new Error('Sign in to ClubOps before filling the form.');
        const value = await extensionRead(api, me, data.request);
        reply({ ok: true, value });
      } catch (error) {
        reply({ ok: false, error: error instanceof Error ? error.message : 'Refresh ClubOps.' });
      }
    };
    window.addEventListener('message', receive);
    return () => {
      active = false;
      window.removeEventListener('message', receive);
    };
  }, [api, me, signedOut, signingOut]);
  return null;
}
