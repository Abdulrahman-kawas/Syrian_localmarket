import { Link, useSearchParams } from 'react-router';

interface TabsProps {
  name: string;
  label: string;
  options: readonly (readonly [value: string, label: string])[];
}
/** Parts of one page, each with its own address. The first one is the page as it opens. */
export function Tabs({ name, label, options }: TabsProps) {
  const [params] = useSearchParams();
  const now = params.get(name) ?? options[0]?.[0];
  return (
    <nav className="tabs" aria-label={label}>
      {options.map(([value, text], index) => (
        <Link
          key={value}
          to={index === 0 ? '?' : `?${name}=${value}`}
          aria-current={value === now || undefined}
        >
          {text}
        </Link>
      ))}
    </nav>
  );
}
