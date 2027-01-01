import { useWindowDimensions } from 'react-native';

/** From here on there is room for a list and a map side by side: browsers, and large tablets lying flat. */
const WIDE = 900;
/** Words and forms get no wider than this: longer lines are harder to read. */
export const COLUMN = 640;

export const useWide = (): boolean => useWindowDimensions().width >= WIDE;
/** Width of the column that holds a screen's content. */
export const useColumn = (): number => {
  const { width } = useWindowDimensions();
  return width >= WIDE ? COLUMN : width;
};
