import Svg, { Path } from 'react-native-svg';
import brand from '@/brand.json';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';

/** The name as a picture, in the script of the current language: never both scripts in one word. */
export function Wordmark({ height }: { height: number }) {
  const { language } = useI18n();
  const { colors } = useTheme();
  const mark = brand.marks[language];
  return (
    <Svg
      role="img"
      aria-label={language === 'ar' ? brand.name : brand.nameLatin}
      viewBox={mark.viewBox}
      width={(height * mark.width) / mark.height}
      height={height}
    >
      <Path fill={colors.ink} d={mark.letters} />
      <Path fill={colors.star} fillRule="evenodd" d={mark.stars} />
    </Svg>
  );
}
