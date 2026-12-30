import { StyleSheet, View } from 'react-native';
import { space } from '@/theme/tokens';
import { CodeBoxes, Keypad } from './Keypad';

interface CodeEntryProps {
  value: string;
  length: number;
  onChange: (value: string) => void;
  onComplete?: (value: string) => void;
  wrong?: boolean;
  disabled?: boolean;
}

/** Boxes and big keys together, edge to edge. */
export function CodeEntry({ value, length, onChange, onComplete, wrong, disabled }: CodeEntryProps) {
  return (
    <View style={styles.entry}>
      <View style={styles.boxes}>
        <CodeBoxes value={value} length={length} wrong={wrong} />
      </View>
      <Keypad value={value} length={length} onChange={onChange} onComplete={onComplete} disabled={disabled} />
    </View>
  );
}

const styles = StyleSheet.create({
  entry: { gap: space.lg },
  boxes: { paddingHorizontal: space.gutter },
});
