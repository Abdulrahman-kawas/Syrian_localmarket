import { useEffect, useEffectEvent, useRef, useState, type ComponentRef } from 'react';
import { View } from 'react-native';
import { useI18n } from '@/i18n';
import type { GoogleProps } from './google';

interface Answer {
  credential?: string;
}
interface Identity {
  initialize: (options: { client_id: string; callback: (answer: Answer) => void }) => void;
  renderButton: (parent: HTMLElement, options: Record<string, string | number>) => void;
}
const identity = () =>
  (globalThis as { google?: { accounts?: { id?: Identity } } }).google?.accounts?.id ?? null;

const SCRIPT = 'https://accounts.google.com/gsi/client';
let loading: Promise<Identity> | null = null;
/** Google may be slow or closed in Syria: asked for only on this screen, once it stands, and again after a failure. */
function loadGoogle(): Promise<Identity> {
  const ready = identity();
  if (ready) return Promise.resolve(ready);
  loading ??= new Promise<Identity>((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.async = true;
    script.onload = () => {
      const loaded = identity();
      if (loaded) resolve(loaded);
      else reject(new Error('Google sent something else'));
    };
    script.onerror = () => reject(new Error('Google did not answer'));
    document.head.append(script);
  }).catch((error: unknown) => {
    loading = null;
    throw error;
  });
  return loading;
}

export const googleHere = true;
const HEIGHT = 44;

/** Google draws its own button here, in its own frame. Until it does, its place stays empty. */
export function GoogleButton({ clientId, onCredential, onProblem, above }: GoogleProps) {
  const { language } = useI18n();
  const box = useRef<ComponentRef<typeof View>>(null);
  const [shown, setShown] = useState(false);
  const answered = useEffectEvent(({ credential }: Answer) =>
    credential ? onCredential(credential) : onProblem(),
  );
  useEffect(() => {
    let gone = false;
    loadGoogle()
      .then((google) => {
        const node = box.current as unknown as HTMLElement | null;
        if (gone || !node) return;
        google.initialize({ client_id: clientId, callback: (answer) => !gone && answered(answer) });
        node.replaceChildren();
        google.renderButton(node, {
          type: 'standard',
          size: 'large',
          text: 'continue_with',
          shape: 'rectangular',
          // Its dark one is black and would vanish on a dark ground.
          theme: 'outline',
          locale: language,
          width: Math.min(400, Math.floor(node.getBoundingClientRect().width)),
        });
        setShown(true);
      })
      .catch(() => {
        // No button then. The e-mail field above works without Google.
      });
    return () => {
      gone = true;
    };
  }, [clientId, language]);
  return (
    <>
      {shown ? above : null}
      <View ref={box} style={{ minHeight: HEIGHT, alignItems: 'center' }} />
    </>
  );
}
