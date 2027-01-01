import { StyleSheet, TextInput, View } from 'react-native';
import { useI18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';
import { type } from '@/theme/tokens';
import { CodeBoxes } from './Keypad';

interface CodeFieldProps {
  label: string;
  value: string;
  length: number;
  onChange: (value: string) => void;
  /** Called once, when the last digit is in. */
  onComplete?: (value: string) => void;
  wrong?: boolean;
  disabled?: boolean;
}

/**
 * A code that arrived by mail. An ordinary text field lies unseen over the boxes, so that a code can be pasted,
 * offered by the phone itself, or typed on any keyboard.
 */
export function CodeField({ label, value, length, onChange, onComplete, wrong, disabled }: CodeFieldProps) {
  const { digits } = useI18n();
  return (
    <View>
      <CodeBoxes value={value} length={length} wrong={wrong} />
      <TextInput
        autoFocus
        caretHidden
        aria-label={label}
        value={digits(value)}
        editable={!disabled}
        inputMode="numeric"
        autoComplete="one-time-code"
        textContentType="oneTimeCode"
        maxFontSizeMultiplier={1}
        onChangeText={(text) => {
          const typed = toLatinDigits(text).replace(/\D/g, '').slice(0, length);
          onChange(typed);
          if (typed.length === length && typed !== value) onComplete?.(typed);
        }}
        style={styles.input}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  input: {
    position: 'absolute',
    top: 0,
    bottom: 0,
    start: 0,
    end: 0,
    opacity: 0,
    // Browsers on iPhones zoom in on smaller text.
    fontSize: type.input.fontSize,
  },
});
