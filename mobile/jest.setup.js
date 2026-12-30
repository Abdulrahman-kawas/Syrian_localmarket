// Storage that lives as long as one test file, in place of the phone's database and keystore.
jest.mock('expo-sqlite/kv-store', () => {
  const data = new Map();
  return {
    __esModule: true,
    default: {
      getItemSync: (key) => data.get(key) ?? null,
      setItemSync: (key, value) => void data.set(key, value),
      removeItemSync: (key) => void data.delete(key),
    },
  };
});
jest.mock('expo-secure-store', () => {
  const data = new Map();
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => void data.set(key, value),
    deleteItemAsync: async (key) => void data.delete(key),
  };
});
jest.mock(
  'react-native-safe-area-context',
  () => require('react-native-safe-area-context/jest/mock').default,
);
// The phone is online in tests, and nothing changes that by itself.
jest.mock('expo-network', () => ({
  addNetworkStateListener: () => ({ remove: () => {} }),
  getNetworkStateAsync: async () => ({ isConnected: true }),
}));
// Neither animation library runs without its native half. Under Jest every movement is already at its end.
jest.mock('react-native-worklets', () => ({ scheduleOnRN: (run, ...values) => run(...values) }));
jest.mock('react-native-reanimated', () => {
  const { FlatList, ScrollView, View } = require('react-native');
  const { useState } = require('react');
  const shared = (initial) => {
    let value = initial;
    return {
      get: () => value,
      set: (next) => void (value = typeof next === 'function' ? next(value) : next),
    };
  };
  return {
    __esModule: true,
    default: { View, ScrollView, FlatList },
    Easing: { in: () => null, out: () => null, inOut: () => null, cubic: null, linear: null },
    interpolate: (_value, _input, output) => output[0],
    Extrapolation: { CLAMP: 'clamp' },
    useAnimatedStyle: (style) => style(),
    useAnimatedScrollHandler: () => () => {},
    useReducedMotion: () => false,
    useSharedValue: (initial) => useState(() => shared(initial))[0],
    withTiming: (to, _options, done) => {
      done?.(true);
      return to;
    },
  };
});
