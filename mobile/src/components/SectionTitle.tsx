import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { Txt } from './Txt';

export function SectionTitle({ text }: { text: string }) {
  const { accent } = useTheme();
  return (
    <View style={styles.title}>
      <Txt variant="heading" role="heading" color={accent}>
        {text}
      </Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  title: { paddingHorizontal: space.gutter, paddingTop: space.lg, paddingBottom: space.xs },
});
