import { useI18n } from '@/i18n';
import { Banner } from './Banner';
import { Button } from './Button';

interface DevCodeProps {
  code: string;
  onFill: (code: string) => void;
  busy?: boolean;
}

/** While no mail service is set up, the server sends the code in its answer, and the screen passes it on. */
export function DevCode({ code, onFill, busy }: DevCodeProps) {
  const { t, digits } = useI18n();
  return (
    <>
      <Banner text={t('auth.devCode', { code: digits(code) })} />
      <Button
        kind="secondary"
        icon="check"
        label={t('auth.fillCode')}
        busy={busy}
        onPress={() => onFill(code)}
      />
    </>
  );
}
