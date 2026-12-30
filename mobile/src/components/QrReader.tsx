import { CameraView, useCameraPermissions } from 'expo-camera';
import { useState } from 'react';
import { Linking, StyleSheet, View } from 'react-native';
import { DEV_TOOLS } from '@/api/config';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, space } from '@/theme/tokens';
import { Button } from './Button';
import { Field } from './Field';
import { Txt } from './Txt';

interface QrReaderProps {
  onText: (text: string) => void;
  paused: boolean;
}

export function QrReader({ onText, paused }: QrReaderProps) {
  const { t } = useI18n();
  const { soft } = useTheme();
  const [permission, ask] = useCameraPermissions();
  const [pasted, setPasted] = useState('');
  return (
    <View style={styles.reader}>
      {permission?.granted ? (
        <View style={[styles.frame, { borderColor: soft }]}>
          <CameraView
            style={styles.camera}
            facing="back"
            barcodeScannerSettings={{ barcodeTypes: ['qr'] }}
            onBarcodeScanned={paused ? undefined : ({ data }) => onText(data)}
          />
        </View>
      ) : (
        <View style={styles.words}>
          {permission?.status === 'denied' ? <Txt>{t('finish.scanDenied')}</Txt> : null}
          <Button
            icon="camera"
            label={t('finish.scanAllow')}
            onPress={() =>
              void (permission?.canAskAgain === false ? Linking.openSettings().catch(() => {}) : ask())
            }
          />
        </View>
      )}
      <Txt align="center">{t('finish.scanHint')}</Txt>
      {DEV_TOOLS ? (
        <View style={styles.words}>
          <Field
            label={t('finish.pasteLabel')}
            value={pasted}
            onChangeText={setPasted}
            autoCapitalize="none"
          />
          <Button kind="secondary" label={t('finish.confirm')} onPress={() => onText(pasted.trim())} />
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  reader: { gap: space.md, paddingTop: space.md },
  frame: {
    alignSelf: 'center',
    width: 280,
    height: 280,
    borderWidth: 6,
    borderRadius: radius.card,
    overflow: 'hidden',
  },
  camera: { flex: 1 },
  words: { paddingHorizontal: space.gutter, gap: space.md },
});
