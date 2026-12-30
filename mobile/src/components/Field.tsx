import { useId, useState } from 'react';
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';
import { useI18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space, type } from '@/theme/tokens';
import { FieldNote } from './FieldNote';
import { Icon } from './Icon';
import type { IconName } from './icons';
import { Txt } from './Txt';

interface FieldProps extends Omit<
  TextInputProps,
  'style' | 'value' | 'onChangeText' | 'placeholderTextColor'
> {
  label: string;
  /** Search boxes show an icon and a placeholder; the label is still read aloud. */
  hideLabel?: boolean;
  value: string;
  onChangeText: (value: string) => void;
  hint?: string;
  error?: string;
  icon?: IconName;
  /** Digits only. Accepts Arabic and Persian keyboards and always returns 0-9. */
  numeric?: boolean;
}

export function Field({
  label,
  hideLabel,
  value,
  onChangeText,
  hint,
  error,
  icon,
  numeric,
  multiline,
  ...rest
}: FieldProps) {
  const { colors, accent } = useTheme();
  const { direction, digits } = useI18n();
  const [focused, setFocused] = useState(false);
  const noteId = useId();
  return (
    <View style={styles.field}>
      {hideLabel ? null : <Txt variant="bodyBold">{label}</Txt>}
      <View
        style={[
          styles.box,
          {
            backgroundColor: colors.raised,
            borderColor: error ? colors.danger : focused ? accent : colors.control,
          },
          (focused || error) && styles.boxStrong,
        ]}
      >
        {icon ? <Icon name={icon} size={20} color={colors.inkSoft} /> : null}
        <TextInput
          {...rest}
          aria-label={label}
          aria-describedby={error || hint ? noteId : undefined}
          aria-invalid={Boolean(error)}
          value={numeric ? digits(value) : value}
          onChangeText={(text) => onChangeText(numeric ? toLatinDigits(text).replace(/\D/g, '') : text)}
          inputMode={numeric ? 'numeric' : rest.inputMode}
          multiline={multiline}
          maxFontSizeMultiplier={type.input.max}
          placeholderTextColor={colors.inkSoft}
          selectionColor={accent}
          onFocus={(event) => {
            setFocused(true);
            rest.onFocus?.(event);
          }}
          onBlur={(event) => {
            setFocused(false);
            rest.onBlur?.(event);
          }}
          style={[
            styles.input,
            numeric && styles.numeric,
            multiline && styles.multiline,
            { color: colors.ink, writingDirection: direction },
          ]}
        />
      </View>
      <FieldNote id={noteId} hint={hint} error={error} />
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: space.xs },
  box: {
    minHeight: size.touch + 2,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.md,
    borderWidth: border.control,
    borderRadius: radius.control,
  },
  // The border grows inwards, so nothing around the field moves.
  boxStrong: { borderWidth: border.selected, paddingHorizontal: space.md + border.control - border.selected },
  input: {
    flex: 1,
    minWidth: 0,
    paddingVertical: space.sm,
    fontFamily: type.input.fontFamily,
    fontSize: type.input.fontSize,
    textAlign: 'start',
    // The box shows the focus. Chrome ignores a width of 0 while the style is its own "auto".
    outlineStyle: 'solid',
    outlineWidth: 0,
  },
  numeric: { fontFamily: type.inputDigits.fontFamily, fontSize: type.inputDigits.fontSize },
  multiline: { minHeight: 96, textAlignVertical: 'top' },
});
