import brand from '../brand.json';
import { useI18n } from '../i18n';

/** The name as a picture, in the script of the current language. `name` is what a screen reader says. */
export function Wordmark({ name }: { name: string }) {
  const { language } = useI18n();
  const { viewBox, letters, stars } = brand.marks[language];
  return (
    <svg className="wordmark" role="img" aria-label={name} viewBox={viewBox}>
      <path fill="currentColor" d={letters} />
      <path className="stars" fillRule="evenodd" d={stars} />
    </svg>
  );
}
