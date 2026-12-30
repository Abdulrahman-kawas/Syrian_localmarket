/** One stroke, square ends, sharp corners. 24x24, drawn with stroke width 2. */
export const icons = {
  near: 'M4 6h16M4 12h16M4 18h10',
  map: 'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3ZM9 3v15M15 6v15',
  dates: 'M4 5h16v16H4ZM4 10h16M8 2v5M16 2v5M8 15l3 3 5-5',
  chat: 'M3 4h18v13H11l-5 4v-4H3ZM7 9h10M7 13h6',
  me: 'M12 3a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9ZM3 21c1-4 4-6 9-6s8 2 9 6',
  give: 'M3 11h18c0 6-4 9-9 9s-9-3-9-9ZM12 2v6M9 5h6',
  search: 'M10 3a7 7 0 1 1 0 14 7 7 0 0 1 0-14ZM15 15l6 6',
  pin: 'M12 21C7 15 5 12 5 9a7 7 0 0 1 14 0c0 3-2 6-7 12ZM12 7v4',
  scan: 'M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5M7 12h10',
  keys: 'M4 3h16v18H4ZM8 7.5h2M14 7.5h2M8 12h2M14 12h2M8 16.5h2M14 16.5h2',
  tiles:
    'M3 3h5v5H3ZM10 3h5v5h-5ZM17 3h4v5h-4ZM3 10h5v5H3ZM10 10h5v5h-5ZM17 10h4v5h-4ZM3 17h5v4H3ZM10 17h5v4h-5ZM17 17h4v4h-4Z',
  offline: 'M7 2h10v20H7ZM3 4l18 17',
  next: 'M9 4l8 8-8 8',
  down: 'M4 8l8 8 8-8',
  shop: 'M3 9l2-6h14l2 6v3H3ZM5 12v9h14v-9M10 21v-6h4v6',
  back: 'M15 4l-8 8 8 8',
  shield: 'M12 2l8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6Z',
  phone: 'M5 3h4l2 6-3 2c1 3 3 5 6 6l2-3 5 2v4c-9 2-18-8-16-17Z',
  directions: 'M12 2l10 10-10 10L2 12ZM8 15v-4h7M12 8l3 3-3 3',
  lock: 'M5 11h14v10H5ZM8 11V7a4 4 0 0 1 8 0v4',
  locate: 'M12 5a7 7 0 1 1 0 14 7 7 0 0 1 0-14ZM12 1v5M12 18v5M1 12h5M18 12h5',
  check: 'M3 12l6 7L21 5',
  close: 'M5 5l14 14M19 5L5 19',
  plus: 'M12 4v16M4 12h16',
  minus: 'M4 12h16',
  erase: 'M8 5h14v14H8l-6-7ZM12 9l6 6M18 9l-6 6',
  camera: 'M3 7h5l2-3h4l2 3h5v13H3ZM12 10a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7Z',
  send: 'M3 4l19 8-19 8 3-8ZM6 12h9',
  swap: 'M3 8h17M15 3l5 5-5 5M21 16H4M9 11l-5 5 5 5',
  cube: 'M12 3l8 4.5v9L12 21l-8-4.5v-9ZM4 7.5l8 4.5 8-4.5M12 12v9',
  north: 'M12 3l6 17-6-4-6 4Z',
  alert: 'M12 3l10 18H2ZM12 10v5M12 17v2',
} as const;

export type IconName = keyof typeof icons;

/**
 * Icons that point along the reading direction and flip with it. `back` points to the start side.
 * `erase` never flips: codes are typed left to right in both languages.
 */
export const directional: ReadonlySet<IconName> = new Set(['back', 'next', 'directions', 'near', 'send']);
