import type { PropsWithChildren } from 'react';
import { StyleSheet, View } from 'react-native';
import { space } from '@/theme/tokens';
import { FieldNote } from './FieldNote';
import { Txt } from './Txt';

/** One question whose answer is chosen, not typed: its name, the choices, and what is wrong or worth knowing. */
export function Group({
  title,
  hint,
  error,
  children,
}: PropsWithChildren<{ title?: string; hint?: string; error?: string }>) {
  return (
    <View style={styles.group}>
      {title ? <Txt variant="bodyBold">{title}</Txt> : null}
      {children}
      <FieldNote hint={hint} error={error} />
    </View>
  );
}

const styles = StyleSheet.create({ group: { gap: space.sm } });
