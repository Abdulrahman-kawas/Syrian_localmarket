import type { ReactNode } from 'react';
import { Platform, TurboModuleRegistry } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';

export interface GoogleProps {
  /** `Config.sign_in.google_client_id`. */
  clientId: string;
  /** What Google signed about this person. Only the server can judge it. */
  onCredential: (credential: string) => void;
  onProblem: () => void;
  /** Stands above the button, and only when there is one. */
  above: ReactNode;
}

type Library = typeof import('@react-native-google-signin/google-signin');
/**
 * Expo Go has no Google part, so the library may not even be loaded there. An iPhone build would need a client
 * address of its own, which the server does not send yet. In both cases e-mail does it alone.
 */
export const googleHere = Platform.OS === 'android' && TurboModuleRegistry.get('RNGoogleSignin') !== null;

/** Google's own button, as its rules ask for. */
export function GoogleButton({ clientId, onCredential, onProblem, above }: GoogleProps) {
  const { scheme } = useTheme();
  const { GoogleSignin, GoogleSigninButton } =
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    require('@react-native-google-signin/google-signin') as Library;
  const ask = async () => {
    try {
      GoogleSignin.configure({ webClientId: clientId });
      await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
      // Otherwise it takes the account from the last time without asking which one.
      await GoogleSignin.signOut();
      const answer = await GoogleSignin.signIn();
      if (answer.type !== 'success') return;
      if (answer.data.idToken) onCredential(answer.data.idToken);
      else onProblem();
    } catch {
      onProblem();
    }
  };
  return (
    <>
      {above}
      <GoogleSigninButton
        size={GoogleSigninButton.Size.Wide}
        color={scheme}
        onPress={() => void ask()}
        style={{ alignSelf: 'center' }}
      />
    </>
  );
}
